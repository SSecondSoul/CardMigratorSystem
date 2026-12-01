"""Vue Options objects use JavaScript last-definition semantics, not first match."""
from hashlib import sha256
import json
import unittest
from test_modular_system import PROJECT
from card_migration_system.adapters.ssm import SSMExtractor
from card_migration_system.config import load_settings
from card_migration_system.prompts.migration import generation_messages

BODY='''<template><section><button @click="activate">{{value}}</button></section></template>
<script>module.exports={name:'OptionPanel',data(){return {value:0}},
methods:{obsoleteHandlerZZZ(){this.value=-1}},
methods:{activate(){this.value=2},makeRows(){return [{id:1,label:'source-record'}]}}};</script>'''


class SourceOptionResolutionTests(unittest.TestCase):
    def extract(self,source=BODY):
        content=source.encode('utf-8')
        return SSMExtractor(PROJECT/'engine').extract(content,'OptionPanel.vue',sha256(content).hexdigest())['ssm']

    def test_only_the_effective_last_methods_block_reaches_ssm(self):
        for source in (BODY,BODY.replace('module.exports=','export default ')):
            with self.subTest(source=source):
                options=self.extract(source)['script']['options']
                self.assertEqual([m['name'] for m in options['methods']],['activate','makeRows'])
                self.assertIn('source-record',options['methods'][1]['body_full'])
                self.assertNotIn('obsoleteHandlerZZZ',json.dumps(options['methods']))

    def test_generation_gets_active_method_bodies_not_shadowed_root_methods(self):
        source=self.extract()
        settings=load_settings(project_root=PROJECT,environ={})
        messages,audit=generation_messages(settings,source,[])
        content='\n'.join(m['content'] for m in messages)
        self.assertIn('makeRows',content)
        self.assertIn('source-record',content)
        self.assertNotIn('obsoleteHandlerZZZ',content)
        self.assertEqual(audit['strategy'],'ssm')

    def test_data_props_computed_and_watch_use_their_last_root_definitions(self):
        source='''<template><section>{{value}}</section></template><script>export default {
data(){return {obsoleteStateZZZ:1}},data(){return {value:2}},
props:{obsoletePropZZZ:String},props:{activeProp:String},
computed:{obsoleteComputedZZZ(){return 1}},computed:{activeComputed(){return 2}},
watch:{value(){console.log('obsoleteWatchZZZ')}},watch:{value(){console.log('activeWatch')}}
}</script>'''
        options=self.extract(source)['script']['options']
        self.assertEqual([x['name'] for x in options['data']],['value'])
        self.assertEqual([x['name'] for x in options['props']],['activeProp'])
        self.assertEqual([x['name'] for x in options['computed']],['activeComputed'])
        self.assertIn('activeWatch',json.dumps(options['watch']))
        self.assertNotIn('obsoleteWatchZZZ',json.dumps(options['watch']))

    def test_no_source_function_is_executed_during_ast_extraction(self):
        source=BODY.replace('this.value=-1',"throw new Error('never-run-obsolete')").replace('this.value=2',"throw new Error('never-run-active')")
        methods=self.extract(source)['script']['options']['methods']
        self.assertEqual([m['name'] for m in methods],['activate','makeRows'])
        self.assertIn('never-run-active',methods[0]['body_full'])

    def test_ordinary_single_option_blocks_remain_unchanged(self):
        source=BODY.replace('methods:{obsoleteHandlerZZZ(){this.value=-1}},','')
        options=self.extract(source)['script']['options']
        self.assertEqual([m['name'] for m in options['methods']],['activate','makeRows'])
        self.assertEqual([x['name'] for x in options['data']],['value'])


if __name__=='__main__':
    unittest.main()
