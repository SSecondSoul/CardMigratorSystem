"""Registered child prop copies replace only inert bootstrap objects."""
import json
import subprocess
import unittest
from unittest.mock import patch

import test_inline_initial_state_staging_v17 as probe
from test_modular_system import PROJECT
from card_migration_system.adapters.syntax import target_syntax
from card_migration_system.config import load_settings


def source(extra=''):
    return '''<template><main><edit-panel :config="config"/></main></template><script>
const Panel={props:['config'],data(){return {draft:{...this.config},busy:false}},template:'<div>{{draft.value}}</div>'EXTRA};
module.exports={components:{'edit-panel':Panel},data(){return {config:{value:17}}}};</script>'''.replace('EXTRA', extra)


def target(value='{value:5,nested:{visible:false}}', extra=''):
    return '''<template><main><edit-panel config="{{config}}"/></main></template><script>
const san=require('san');const Panel=san.defineComponent({dataTypes:{config:san.DataTypes.object},
initData(){return {config:{},draft:VALUE,busy:true}},template:'<div>{{draft.value}}</div>'EXTRA});
module.exports=san.defineComponent({components:{'edit-panel':Panel},initData(){return {config:{value:17}}}});</script>'''.replace('VALUE',value).replace('EXTRA',extra)


def propose(s,c):
    with patch.object(probe,'STAGE',PROJECT/'browser/inline-initial-state.mjs'):
        return probe.propose(s,c)


class PropPlaceholderProductionTests(unittest.TestCase):
    def test_plain_object_is_replaced_by_existing_one_time_copy_rule(self):
        result=propose(source(),target())
        self.assertEqual(len(result['edits']),2)
        self.assertEqual({e['rule'] for e in result['edits']},
                         {'source_registered_child_shallow_prop_initialization_v1'})
        self.assertEqual(propose(source(),result['code'])['edits'],[])
        self.assertIn('busy: true',result['code'])

    def test_effectful_and_nonobject_defaults_remain_untouched(self):
        for value in ('derive()','{...cache}','{get value(){return 5}}','{[key]:5}',
                      "{'__proto__':{value:5}}",'[5]','5'):
            with self.subTest(value=value):
                self.assertEqual(propose(source(),target(value))['edits'],[])

    def test_eager_consumers_and_unknown_hooks_are_not_overwritten(self):
        for s,c in ((source(',watch:{config(){}}'),target()),
                    (source(',computed:{current(){return this.draft.value}}'),target()),
                    (source(',created(){this.consume(this.draft)}'),target()),
                    (source(),target(extra=",computed:{current(){return this.data.get('draft').value}}")),
                    (source(),target(extra=',watch:{config(){}}')),
                    (source(),target(extra=",inited(){this.data.set('busy',false)}")),
                    (source(),target(extra=',beforeInit(){}')),
                    (source(',methods:{draft(){}}'),target()),
                    (source(',mixins:[shared]'),target())):
            with self.subTest(source=s,target=c):self.assertEqual(propose(s,c)['edits'],[])

    def test_real_san_constructor_preserves_shallow_copy_and_no_source_watch(self):
        repaired=propose(source(),target())['code']
        program=r'''const fs=require('fs'),vm=require('vm'),assert=require('assert/strict');
const p=JSON.parse(fs.readFileSync(0,'utf8')),{parse}=require('@vue/compiler-sfc'),san=require('san');
const module={exports:{}};
vm.runInNewContext(parse(p.code).descriptor.script.content,{module,require:n=>{assert.equal(n,'san');return san;}},{timeout:1000});
const C=module.exports.prototype.components['edit-panel'],config={value:77,nested:{visible:true},extra:'caller'};
const instance=new C({data:{config}}),draft=instance.data.get('draft');
assert.equal(draft.value,77);assert.equal(draft.extra,'caller');assert.notEqual(draft,config);
assert.equal(draft.nested,config.nested);assert.equal(instance.data.get('busy'),true);
instance.data.set('config',{value:99});assert.equal(instance.data.get('draft').value,77);
instance.dispose();process.stdout.write(JSON.stringify({passed:true}));'''
        result=subprocess.run(['node','-e',program],cwd=PROJECT/'engine',
            input=json.dumps({'code':repaired}),text=True,encoding='utf-8',capture_output=True,check=True,timeout=30)
        self.assertTrue(json.loads(result.stdout)['passed'])

    def test_production_syntax_dispatch_applies_and_revalidates_the_edit(self):
        settings=load_settings(project_root=PROJECT,environ={})
        result=target_syntax(settings,source(),target(),normalize=True)
        self.assertEqual(result['after']['status'],'pass')
        self.assertIn('source_registered_child_shallow_prop_initialization_v1',
                      {e['rule'] for e in result['changes']})
        self.assertEqual(target_syntax(settings,source(),result['code'],normalize=True)['code'],result['code'])

    def test_frozen_generated_settings_form_is_repaired_without_source_names_in_rule(self):
        root=PROJECT.parent/'experiment_runs/generation_repairs_v7_20261201'
        row=next(r for r in json.loads((root/'before/corpus.json').read_bytes()) if r['sample']['id']=='MonitoringDashboard')
        s=(PROJECT.parent/'experiment_runs'/row['batch']/row['sample']['frozen_vue']).read_text(encoding='utf-8')
        c=(root/'frontend_v21_remaining_three/MonitoringDashboard/candidate.san').read_text(encoding='utf-8')
        result=propose(s,c)
        self.assertEqual(len(result['edits']),2)
        self.assertEqual(propose(s,result['code'])['edits'],[])
        self.assertEqual(c.split('<style',1)[1],result['code'].split('<style',1)[1])


if __name__=='__main__':unittest.main()
