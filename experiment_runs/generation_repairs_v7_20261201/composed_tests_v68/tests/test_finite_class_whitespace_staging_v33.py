"""Source finite class-map serialization, including exact raw class values."""
import json
import subprocess
import unittest
from test_modular_system import PROJECT
from card_migration_system.adapters.browser import BrowserEvaluator
from card_migration_system.config import load_settings
from card_migration_system.runtime import profile
from card_migration_system.stages.dom_comparison import compare_dom

STAGE=PROJECT.parent/'experiment_runs/v33_class_whitespace_stage.cjs'
SOURCE='''<template><main><button @click="cycle">cycle</button><div class="base" :class="{active:on,compact:dense}">State</div></main></template><script>module.exports={data(){return {on:false,dense:false,index:0}},methods:{cycle(){this.index++;this.on=this.index%2===1;this.dense=this.index>=2}}}</script>'''
TARGET='''<template><main><button on-click="cycle">cycle</button><div class="base {{on?'active':''}} {{dense?'compact':''}}">State</div></main></template><script>const san=require('san');module.exports=san.defineComponent({initData(){return {on:false,dense:false,index:0}},cycle(){const index=this.data.get('index')+1;this.data.set('index',index);this.data.set('on',index%2===1);this.data.set('dense',index>=2)}})</script>'''


def propose(source,code,repair=True):
    result=subprocess.run(['node',str(STAGE)],input=json.dumps(dict(vue=source,code=code,repair=repair)),
        text=True,encoding='utf-8',capture_output=True,check=True,timeout=40)
    data=json.loads(result.stdout)
    if 'error' in data:raise AssertionError(data['error'])
    return data


class FiniteClassWhitespaceStagingTests(unittest.TestCase):
    def test_readonly_detects_pending_physical_serialization_not_a_global_class_waiver(self):
        before=propose(SOURCE,TARGET,False)
        self.assertEqual(before['code'],TARGET)
        self.assertIn('source_class_binding_not_landed',{e['code'] for e in before['findings']})
        result=propose(SOURCE,TARGET)
        self.assertIn('source_ordered_class_string_normalization_v33',result['changes'])
        self.assertEqual(result['code'].split('<script>')[1],TARGET.split('<script>')[1])
        self.assertEqual(propose(SOURCE,result['code'])['code'],result['code'])
        self.assertEqual(propose(SOURCE,result['code'],False)['findings'],[])

    def test_raw_dom_class_strings_match_all_boolean_combinations(self):
        settings=load_settings(project_root=PROJECT,environ={})
        raw=BrowserEvaluator(settings,profile(settings)).evaluate(SOURCE,propose(SOURCE,TARGET)['code'],{},[
            {'name':'active','type':'click','selector':'button'},
            {'name':'compact','type':'click','selector':'button'},
            {'name':'both','type':'click','selector':'button'}])
        for side in ('vue','san'):
            self.assertEqual(raw[side]['errors'],[])
            self.assertEqual(len(raw[side]['snapshots']),4)
        for a,b in zip(raw['vue']['snapshots'],raw['san']['snapshots']):
            self.assertEqual(compare_dom(a['dom'],b['dom'])['raw_metric']['distance'],0,a['name'])

    def test_unknown_class_token_or_condition_does_not_receive_this_proof(self):
        for target in (TARGET.replace("'active'","'outside'"),TARGET.replace("on?'active'","!on?'active'"),
                       TARGET.replace("on?'active'","unknown()?'active'")):
            result=propose(SOURCE,target)
            self.assertNotIn('source_ordered_class_string_normalization_v33',result['changes'])

    def test_equivalent_js_quote_spelling_still_matches_complete_class_proof(self):
        source=SOURCE.replace(':class="{active:on,compact:dense}"', ':class=\'{active:kind === "x",compact:dense}\'').replace('on:false,','kind:"x",on:false,')
        target=TARGET.replace("on?'active':''", "kind==='x'?'active':''").replace('on:false,','kind:"x",on:false,')
        result=propose(source,target)
        self.assertIn('source_ordered_class_string_normalization_v33',result['changes'])
        self.assertEqual(propose(source,result['code'],False)['findings'],[])

    def test_unsafe_quote_delimiter_is_not_guessed(self):
        source=SOURCE.replace('{active:on,compact:dense}',"{active:label === 'x',compact:dense}").replace('on:false,','label:"x",on:false,')
        target=TARGET.replace("on?'active':''",'label===&quot;x&quot;?\'active\':\'\'').replace('on:false,','label:"x",on:false,')
        # Use a single-quoted HTML value so the JS double quotes are real bytes,
        # not entities. The Source getter semantics remain exactly the same.
        target=target.replace('class="base {{label===&quot;x&quot;?\'active\':\'\'}} {{dense?\'compact\':\'\'}}"',
                              'class=\'base {{label==="x"?"active":""}} {{dense?"compact":""}}\'')
        result=propose(source,target)
        # The target quote cannot contain canonical single-quoted JS leaves;
        # encoded/unsafe serialization remains unmodified rather than guessed.
        self.assertNotIn('source_ordered_class_string_normalization_v33',result['changes'])


if __name__=='__main__':unittest.main()
