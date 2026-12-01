"""Source option resolution agrees with JS without relaxing target ambiguity."""
import json
import subprocess
import unittest
from hashlib import sha256
from test_modular_system import PROJECT
from card_migration_system.adapters.legacy_checks import legacy_stage
from card_migration_system.adapters.ssm import SSMExtractor

SOURCE='''<template><button @click="activate">{{value}}</button></template><script>
export default {data(){return {value:0}},methods:{obsolete(){this.value=-1}},
methods:{activate(){this.value=2},makeRows(){return [{id:1}]}}}</script>'''
TARGET='''<template><button on-click="activate">{{value}}</button></template><script>
const san=require('san');module.exports=san.defineComponent({initData(){return {value:0}},METHODS})</script>'''


class SourceOptionValidationTests(unittest.TestCase):
    def validate(self,methods):
        ssm=SSMExtractor(PROJECT/'engine').extract(SOURCE.encode(),'Options.vue',sha256(SOURCE.encode()).hexdigest())['ssm']
        result=legacy_stage(PROJECT/'engine','validate',source=SOURCE,code=TARGET.replace('METHODS',methods),ssm=ssm)
        return result['validation_errors']

    def inspect_source(self,body):
        script="""const p=require('@babel/parser'),m=require('./source_render_call_semantics.cjs');
const s=JSON.parse(require('fs').readFileSync(0,'utf8')),ast=p.parse('export default '+s,{sourceType:'module'});
const o=m.sourceParent(ast);console.log(JSON.stringify(o?o.properties.map(x=>m.one(o,'methods')===x?'methods:'+x.value.properties.map(p=>p.key.name).join(','):x.key.name):null));"""
        result=subprocess.run(['node','-e',script],cwd=PROJECT/'engine/migration_pipeline/utils',input=json.dumps(body),
            text=True,encoding='utf-8',capture_output=True,check=True)
        return json.loads(result.stdout)

    def test_missing_active_methods_are_not_hidden_by_duplicate_source_options(self):
        errors=self.validate('obsolete(){this.data.set("value",-1)}')
        missing=[e for e in errors if e['code']=='source_method_interface_not_landed']
        self.assertEqual({e['location'] for e in missing},{'script.methods.activate','script.methods.makeRows'})

    def test_only_active_source_methods_are_required(self):
        errors=self.validate('activate(){this.data.set("value",2)},makeRows(){return [{id:1}]}')
        self.assertNotIn('source_method_interface_not_landed',[e['code'] for e in errors])
        self.assertNotIn('obsolete',json.dumps(errors))

    def test_effective_view_preserves_first_key_order_but_last_value(self):
        result=self.inspect_source('{methods:{obsolete(){}},data(){return {}},methods:{activate(){}}}')
        self.assertEqual(result,['methods:activate','data'])

    def test_effectful_spread_dynamic_and_accessor_shadowing_remain_unproven(self):
        for body in ('{methods:sideEffect(),methods:{activate(){}}}',
                '{methods:{[sideEffect()](){}},methods:{activate(){}}}',
                '{...options,methods:{activate(){}}}',
                '{[key]:{},methods:{activate(){}}}',
                '{get methods(){return {}},methods:{activate(){}}}'):
            with self.subTest(body=body):self.assertIsNone(self.inspect_source(body))

    def test_duplicate_target_methods_still_fail(self):
        errors=self.validate('activate(){},activate:0,makeRows(){return []}')
        self.assertIn('missing_event_handlers',[e['code'] for e in errors])


if __name__=='__main__':unittest.main()
