"""Source-owned mutation repair is selected by complete AST bodies, not names."""
import json
import subprocess
import unittest

from test_modular_system import PROJECT
from test_identity_readonly_cache_v95 import actual

PLANNER = PROJECT.parent / 'experiment_runs/v101_owned_writer_plan_stage.cjs'
BRIDGE = PROJECT.parent / 'experiment_runs/v101_owned_writer_runtime_stage.mjs'


def plan(source, target):
    result = subprocess.run(['node', str(PLANNER)], input=json.dumps({'source': source, 'code': target}).encode(),
                            capture_output=True, cwd=PROJECT, timeout=45)
    if result.returncode:
        raise AssertionError(result.stderr.decode('utf8', 'replace')[:600])
    return json.loads(result.stdout)


def pair(source_method, target_method, fields="items:[],settings:{enabled:true}"):
    source = '<template><p>ready</p></template><script>module.exports={data(){return {' + fields + '}},methods:{' + source_method + '}}</script>'
    target = '<template><p>ready</p></template><script>const san=require("san");module.exports=san.defineComponent({initData(){return {' + fields + '}},' + target_method + '})</script>'
    return source, target


class OwnedWriterPlanTests(unittest.TestCase):
    def test_restore_index_edit_and_append_without_replacing_the_owned_root_array(self):
        source, target = pair('commit(index,value){if(index>=0){this.items[index]=value}else{this.items.unshift(value)}}',
            "commit(index,value){if(index>=0){const clone=[...this.data.get('items')];clone[index]=value;this.data.set('items',clone)}else{this.data.set('items',[value,...this.data.get('items')])}}")
        result = plan(source, target)
        self.assertTrue(result['eligible'], result.get('reviews'))
        self.assertEqual([op['kind'] for op in result['methods'][0]['operations']], ['owned_record_set', 'owned_array_unshift'])
        self.assertIn('this.' + result['runtime_name'] + '.set(', result['code'])
        self.assertFalse(result['production_admission'])
        self.assertFalse(result['whole_artifact_reentry_proven'])

    def test_object_clone_and_nested_literal_override_are_physical_identity_repairs(self):
        for source_method, target_method in [
            ('apply(key,value){this.settings[key]=value}', "apply(key,value){const copy={...this.data.get('settings')};copy[key]=value;this.data.set('settings',copy)}"),
            ('hide(){this.settings.enabled=false}', "hide(){this.data.set('settings',{...this.data.get('settings'),enabled:false})}")]:
            with self.subTest(method=source_method):
                result = plan(*pair(source_method, target_method))
                self.assertTrue(result['eligible'], result.get('reviews'))
                self.assertEqual(result['methods'][0]['operations'][0]['kind'], 'owned_record_set')
                self.assertTrue(result['methods'][0]['repair_restores_source_identity_not_a_clone_equivalence_waiver'])
                self.assertFalse(result['arbitrary_external_public_keys_proven'])

    def test_nested_conditional_commit_in_model_transaction_keeps_the_whole_source_method(self):
        result = plan(*pair('move(from,to){if(from<0)return;const [value]=this.items.splice(from,1);if(to>=0){this.items.splice(to,0,value)}}',
            "move(from,to){if(from<0)return;const copy=this.data.get('items').slice();const [value]=copy.splice(from,1);if(to>=0){copy.splice(to,0,value);this.data.set('items',copy)}}"))
        self.assertTrue(result['eligible'], result.get('reviews'))
        self.assertEqual([op['kind'] for op in result['methods'][0]['operations']], ['owned_array_splice', 'owned_array_splice'])

    def test_record_find_alias_and_local_object_are_not_conflated(self):
        result = plan(*pair('change(id){const row=this.items.find(value=>value.id===id);const local={value:0};local.value=1;if(row){row.done=true;row.notes.push(local)}}',
            "change(id){const row=this.data.get('items').find(value=>value.id===id);const local={value:0};local.value=1;if(row){row.done=true;row.notes.push(local)}}"))
        self.assertTrue(result['eligible'], result.get('reviews'))
        self.assertEqual([op['kind'] for op in result['methods'][0]['operations']], ['owned_record_set', 'owned_array_push'])
        self.assertIn('local.value = 1', result['code'])

    def test_changed_business_effect_and_escaping_clone_cannot_borrow_a_match(self):
        source, target = pair('apply(key,value){this.settings[key]=value}',
            "apply(key,value){const copy={...this.data.get('settings')};copy[key]=value;this.data.set('settings',copy);this.changed()}")
        result = plan(source, target)
        self.assertFalse(result['eligible'])
        self.assertEqual(result['code'], target)
        source, target = pair('apply(key,value){this.settings[key]=value}',
            "apply(key,value){const copy={...this.data.get('settings')};copy[key]=value;this.data.set('settings',copy);return copy}")
        self.assertFalse(plan(source, target)['eligible'])

    def test_export_namespace_and_native_shadow_checks_are_not_bypassed(self):
        source, target = pair('hide(){this.settings.enabled=false}', "hide(){this.data.get('settings').enabled=false}")
        for changed in [target.replace('const san=', 'const Math={};const san='), target.replace('</script>', ';module.exports=other;</script>')]:
            result = plan(source, changed)
            self.assertFalse(result['eligible'])
            self.assertEqual(result['code'], changed)
        result = plan(source.replace('<script>', "<script>throw Error('SOURCE_MUST_NOT_EXECUTE');"), target)
        self.assertTrue(result['eligible'])

    def test_current_model_artifacts_receive_generic_writer_proposals_without_rewriting_history(self):
        for sample, required in [('TaskManager', {'handleTaskSubmit', 'toggleTaskStatus', 'addComment', 'moveTask', 'updateSettings', 'hideNotification', 'toggleTag', 'autoSync'}),
                                 ('MonitoringDashboard', {'simulateDataUpdate', 'acknowledgeAlert', 'resolveAlert', 'addLog', 'saveSettings', 'hideNotification', 'initLogs', 'initRequestStats', 'addAlert', 'refreshAllData', 'updateWidth'})]:
            with self.subTest(sample=sample):
                source, target = actual(sample)
                result = plan(source, target)
                self.assertTrue(result['eligible'], result.get('error'))
                self.assertTrue(required.issubset({row['method'] for row in result['methods']}), result['reviews'])
                self.assertEqual(result['target_sha256'], __import__('hashlib').sha256(target.encode()).hexdigest())
                self.assertFalse(result['source_watchers_or_lifecycles_proven'])

    def test_native_san_data_receiver_is_not_confused_with_a_source_business_data_field(self):
        result = plan(*pair('change(){this.data[0].value=2;this.count=this.data[0].value}',
            "change(){this.data.get('data')[0].value=2;this.data.set('count',this.data.get('data')[0].value)}",
            'data:[{value:1}],count:0'))
        self.assertTrue(result['eligible'], result.get('reviews'))
        self.assertIn('this.data.get("data")', result['code'])
        self.assertNotIn('.get("data").get(', result['code'])

    def test_delayed_callback_is_repaired_only_to_an_exact_whole_async_method(self):
        result = plan(*pair('async refresh(){this.loading=true;await new Promise(done=>setTimeout(done,10));this.loading=false}',
            "refresh(){this.data.set('loading',true);setTimeout(()=>{this.data.set('loading',false)},10)}", 'loading:false'))
        self.assertTrue(result['eligible'], result.get('reviews'))
        self.assertIn('async refresh()', result['code'])
        self.assertIn('await new Promise', result['code'])
        source, target = pair('async refresh(){this.loading=true;await new Promise(done=>setTimeout(done,10));this.loading=false}',
            "refresh(){this.data.set('loading',true);setTimeout(()=>{this.data.set('loading',false)},20)}", 'loading:false')
        self.assertFalse(plan(source, target)['eligible'])

    def test_retained_source_prefix_counter_and_nested_tag_array_mutations_are_restored(self):
        result = plan(*pair('append(value){const row={id:++this.counter,value};this.items.unshift(row)}',
            "append(value){const row={id:this.data.get('counter')+1,value};this.data.set('counter',this.data.get('counter')+1);this.data.set('items',[row,...this.data.get('items')])}", 'counter:0,items:[]'))
        self.assertTrue(result['eligible'], result.get('reviews'))
        self.assertEqual([op['kind'] for op in result['methods'][0]['operations']], ['root_update', 'owned_array_unshift'])
        result = plan(*pair('choose(tag){if(this.settings.tags.includes(tag)){this.settings.tags=this.settings.tags.filter(value=>value!==tag)}else{this.settings.tags.push(tag)}}',
            "choose(tag){const tags=this.data.get('settings').tags;if(tags.includes(tag)){this.data.set('settings',{...this.data.get('settings'),tags:tags.filter(value=>value!==tag)})}else{this.data.set('settings',{...this.data.get('settings'),tags:[...tags,tag]})}}", 'settings:{tags:[]}'))
        self.assertTrue(result['eligible'], result.get('reviews'))
        self.assertEqual([op['kind'] for op in result['methods'][0]['operations']], ['owned_record_set', 'owned_array_push'])

    def test_returned_then_chain_requires_the_exact_awaited_promise_and_complete_body(self):
        source, target = pair('async sync(){this.notice("before");await new Promise(done=>setTimeout(done,10));this.notice("after")}',
            'sync(){this.notice("before");return new Promise(resolve=>setTimeout(resolve,10)).then(()=>{this.notice("after")})}')
        result = plan(source, target)
        self.assertTrue(result['eligible'], result.get('reviews'))
        self.assertIn('async sync()', result['code'])
        self.assertTrue(result['methods'][0]['async_completion_contract_restored'])
        self.assertEqual(result['methods'][0]['operations'], [])
        self.assertFalse(plan(source, target.replace('setTimeout(resolve,10)', 'setTimeout(resolve,20)'))['eligible'])
        self.assertFalse(plan(source, target.replace('this.notice("after")', 'return this.notice("after")'))['eligible'])

    def test_update_bridge_preserves_prefix_postfix_string_coercion_and_bigint(self):
        script = '''(async()=>{const {createOwnedWriterBridge}=await import(require('url').pathToFileURL(process.argv[1]));
const writes=[],group={set(record,key,value){writes.push(key);record[key]=value;return value},splice(array,...args){return Array.prototype.splice.apply(array,args)}};
const bridge=createOwnedWriterBridge(group),record={value:'4',big:2n},component={data:{get:k=>record[k],set(k,v){writes.push(k);record[k]=v;return v}}};
const result=[bridge.update(record,'value','++',false),record.value,bridge.updateRoot(component,'value','--',true),record.value,String(bridge.update(record,'big','++',true)),String(record.big)];
const array=[1,2],identity=array;result.push(bridge.array('shift',array,[]),bridge.array('unshift',array,[0]),array===identity,...array);
try{bridge.update({bad:Symbol('no')},'bad','++',false)}catch(error){result.push(error instanceof TypeError)}
process.stdout.write(JSON.stringify({result,writes}));})()'''
        proc = subprocess.run(['node', '-e', script, str(BRIDGE)], capture_output=True, cwd=PROJECT, timeout=30)
        self.assertEqual(proc.returncode, 0, proc.stderr.decode('utf8', 'replace')[:600])
        result = json.loads(proc.stdout)
        self.assertEqual(result['result'], [4, 5, 4, 4, '3', '3', 1, 2, True, 0, 2, True])
        self.assertEqual(result['writes'], ['value', 'value', 'big'])


if __name__ == '__main__':
    unittest.main()
