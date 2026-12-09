"""Source-owned primitive event assignments, not arbitrary inline JavaScript."""
from hashlib import sha256
import json,subprocess,unittest
from test_modular_system import PROJECT
from card_migration_system.config import load_settings
from card_migration_system.runtime import profile
from card_migration_system.adapters.browser import BrowserEvaluator
from card_migration_system.adapters.ssm import SSMExtractor
from card_migration_system.adapters.legacy_checks import legacy_stage

SOURCE='''<template><main><button @click="view = 'all'">all</button><button @click.stop="view = 'open'">open</button><output>{{view}}</output></main></template><script>export default {data(){return {view:'initial'}}}</script><style></style>'''
TARGET='''<template><main><button on-click="view = 'all'">all</button><button on-click="view = 'open'">open</button><output>{{view}}</output></main></template><script>const san=require('san');const DataTypes=san.DataTypes;module.exports=san.defineComponent({dataTypes:{},initData(){return {view:'initial'}}})</script><style></style>'''


def inspect_dom(source,code,repair=False):
    p=subprocess.run(['node',str(PROJECT/'engine/migration_pipeline/utils/source_dom_semantics.cjs')],
        input=json.dumps({'vue':source,'code':code,'repair':repair}).encode(),capture_output=True,timeout=30)
    result=json.loads(p.stdout)
    if p.returncode or result.get('error'):raise AssertionError(result)
    return result


class LiteralEventTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):cls.settings=load_settings(project_root=PROJECT,environ={})

    def test_exact_strings_numbers_null_and_renamed_fields_use_source_owned_handlers(self):
        for literal in ("'all'",'7','-3','null'):
            source=SOURCE.replace("'all'",literal).replace('view','selection')
            code=TARGET.replace("'all'",literal).replace('view','selection')
            before=inspect_dom(source,code)
            self.assertTrue(before['findings'],before)
            repaired=inspect_dom(source,code,True)
            self.assertIn('restored_source_native_event_contract',repaired['changes'])
            self.assertNotIn('on-click="selection =',repaired['code'])
            self.assertEqual(inspect_dom(source,repaired['code'],True)['changes'],[])
            ssm=SSMExtractor(PROJECT/'engine').extract(source.encode(),'Literal.vue',sha256(source.encode()).hexdigest())['ssm']
            result=legacy_stage(PROJECT/'engine','validate',source=source,code=repaired['code'],ssm=ssm)
            self.assertTrue(result['validation_passed'],result['validation_errors'])

    def test_different_value_scope_props_namespace_and_unknown_expression_are_not_replaced(self):
        for source,code in (
            (SOURCE,TARGET.replace("'all'","'wrong'")),
            (SOURCE.replace('data(){return {view:',"props:{view:String},data(){return {other:"),TARGET),
            (SOURCE.replace('view','data'),TARGET.replace('view','data')),
            (SOURCE.replace('<main>','<main v-for="view in rows">'),TARGET.replace('<main>','<main s-for="view in rows">')),
            (SOURCE.replace("view = 'all'","view = calculate()"),TARGET.replace("view = 'all'","view = calculate()")),
            (SOURCE.replace("view = 'all'","view += 'all'"),TARGET.replace("view = 'all'","view += 'all'")),
            (SOURCE.replace('<button ','<picker ').replace('</button>','</picker>'),TARGET.replace('<button ','<picker ').replace('</button>','</picker>')),
        ):
            with self.subTest(source=source,code=code):
                r=inspect_dom(source,code,True)
                # The independent correct second event may be repaired. The
                # unsafe or mismatched first assignment must remain untouched.
                first=code.split('</button>')[0] if '<button' in code else code.split('</picker>')[0]
                event=first[first.index('on-click='):].split('>')[0]
                self.assertIn(event,r['code'])

    def test_actual_clicks_update_view_and_preserve_stop_bubbling(self):
        source=SOURCE.replace('<main>','<main @click="parent">').replace("data(){return {view:'initial'}}","data(){return {view:'initial'}},methods:{parent(){this.view='parent'}}")
        code=TARGET.replace('<main>','<main on-click="parent">').replace("initData(){return {view:'initial'}}","initData(){return {view:'initial'}},parent(){this.data.set('view','parent')}")
        repaired=inspect_dom(source,code,True)
        self.assertTrue(repaired['changes'])
        raw=BrowserEvaluator(self.settings,profile(self.settings)).evaluate(source,repaired['code'],{},[
            {'name':'all','type':'click','selector':'button'},
            {'name':'open','type':'click','selector':'button:nth-of-type(2)'}])
        self.assertEqual(raw['san']['errors'],[],raw['san']['errors'])
        self.assertEqual(len(raw['vue']['snapshots']),3)
        for a,b in zip(raw['vue']['snapshots'],raw['san']['snapshots']):self.assertEqual(a['dom'],b['dom'])
        def output(n):
            if n.get('tag')=='output':return n['children'][0]['label']
            return next((v for child in n.get('children',[]) if (v:=output(child)) is not None),None)
        self.assertEqual(output(raw['san']['snapshots'][1]['dom']),'#text:parent')
        self.assertEqual(output(raw['san']['snapshots'][2]['dom']),'#text:open')


if __name__=='__main__':unittest.main()
