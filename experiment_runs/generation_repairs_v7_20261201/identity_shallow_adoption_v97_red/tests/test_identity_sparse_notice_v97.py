"""Trusted microfixtures distinguish native array holes and raw prop epochs."""
import json
import subprocess
import unittest
from test_modular_system import PROJECT


def probe(body):
    script="""(async()=>{const url=require('url'),path=require('path'),createRequire=require('module').createRequire,
p=process.argv[1],requireFrontend=createRequire(path.join(p,'frontend/package.json')),
Vue=requireFrontend('@vue/reactivity'),{createIdentityDependencies}=await import(url.pathToFileURL(path.join(p,'../experiment_runs/v94_identity_dependencies_stage.mjs'))),
{createIdentityReadonlyCache}=await import(url.pathToFileURL(path.join(p,'../experiment_runs/v95_identity_readonly_cache_stage.mjs')));
"""+body+"\n})().catch(error=>{process.stdout.write(JSON.stringify({error:error.message}));process.exitCode=2})"
    proc=subprocess.run(['node','-e',script,str(PROJECT)],capture_output=True,text=True,encoding='utf8',check=True,timeout=25)
    return json.loads(proc.stdout)


class IdentitySparseNoticeTests(unittest.TestCase):
    def test_filling_array_hole_with_undefined_does_not_invent_native_splice_notification(self):
        result=probe("""const source=Vue.reactive([,]),target=[,],d=createIdentityDependencies(),owner={};d.markOwned(target);
let sourceNotices=0;const effect=Vue.effect(()=>source.map(value=>value),{scheduler(){sourceNotices++}}),frame=d.begin(()=>({target:{},key:'unused',value:null}));
frame.context.invoke(target,'map',[value=>value]);d.commit(owner,frame);
source.splice(0,1,undefined);const deleted=target.splice(0,1,undefined),notices=d.affected({type:'splice',target,index:0,deleted,insertions:[undefined]});
Vue.stop(effect);process.stdout.write(JSON.stringify({native_notified:sourceNotices>0,target_notified:notices.includes(owner)}));""")
        self.assertEqual(result['native_notified'],result['target_notified'],result)
        self.assertFalse(result['native_notified'])

    def test_raw_shallow_prop_mutation_does_not_advance_source_cache_epoch(self):
        result=probe("""const source=Vue.shallowReactive({flag:false,left:Vue.reactive([]),right:Vue.reactive([1,2]),raw:{n:0}}),
target={flag:false,left:[],right:[1,2],raw:{n:0}},d=createIdentityDependencies();
if(d.markContainer)d.markContainer(target);d.markOwned(target.left);d.markOwned(target.right);
let sourceRuns=0,targetRuns=0;
const child=Vue.computed(()=>source.flag?source.left.reduce((a,b)=>a+b):source.right.reduce((a,b)=>a+b)),
parent=Vue.computed(()=>{sourceRuns++;return [child.value]}),cache=createIdentityReadonlyCache(key=>({target,key,value:target[key]}),{
total(c){return c.root('flag')?c.invoke(c.root('left'),'reduce',[(a,b)=>a+b]):c.invoke(c.root('right'),'reduce',[(a,b)=>a+b])},
summary(c){targetRuns++;return [c.root('total')]}},d);
parent.value;cache.get('summary');source.flag=true;target.flag=true;cache.notify({type:'set',target,key:'flag',oldValue:false,value:true,hadKey:true});
try{parent.value}catch{}try{cache.get('summary')}catch{}
const a=parent.value,b=cache.get('summary');source.raw.n=1;target.raw.n=1;cache.notify({type:'set',target:target.raw,key:'n',oldValue:0,value:1,hadKey:true});
const finalA=parent.value,finalB=cache.get('summary');process.stdout.write(JSON.stringify({sourceRuns,targetRuns,native_same:a===finalA,target_same:b===finalB}));""")
        self.assertEqual(result['sourceRuns'],result['targetRuns'],result)
        self.assertEqual(result['native_same'],result['target_same'],result)
        self.assertTrue(result['native_same'])

    def test_replacing_shallow_prop_does_not_adopt_its_raw_record_as_deep_state(self):
        result=probe("""const source=Vue.shallowReactive({record:{n:0}}),target={record:{n:0}},d=createIdentityDependencies(),owner={};d.markContainer(target);
let sourceNotices=0;const runner=Vue.effect(()=>source.record.n,{scheduler(){sourceNotices++}});
function observe(){const frame=d.begin(key=>({target,key,value:target[key]}));frame.context.get(frame.context.root('record'),'n');d.commit(owner,frame)}
observe();const previous=target.record;source.record={n:1};target.record={n:1};d.affected({type:'set',target,key:'record',hadKey:true,oldValue:previous,value:target.record});
runner();observe();sourceNotices=0;source.record.n=2;target.record.n=2;
const notices=d.affected({type:'set',target:target.record,key:'n',hadKey:true,oldValue:1,value:2});Vue.stop(runner);
process.stdout.write(JSON.stringify({native_notified:sourceNotices>0,target_notified:notices.includes(owner)}));""")
        self.assertEqual(result['native_notified'],result['target_notified'],result)
        self.assertFalse(result['native_notified'])

    def test_plain_prop_array_retains_reactive_parent_record_but_not_its_own_iteration(self):
        result=probe("""const sourceRecord=Vue.reactive({n:0}),targetRecord={n:0},source=Vue.shallowReactive({items:[sourceRecord]}),target={items:[targetRecord]},
d=createIdentityDependencies(),owner={};d.markContainer(target);d.markOwned(targetRecord);
let sourceNotices=0;const runner=Vue.effect(()=>source.items.map(record=>record.n),{scheduler(){sourceNotices++}}),frame=d.begin(key=>({target,key,value:target[key]}));
frame.context.invoke(frame.context.root('items'),'map',[record=>frame.context.get(record,'n')]);d.commit(owner,frame);
source.items.push({n:5});target.items.push({n:5});const first=d.affected({type:'splice',target:target.items,index:1,deleted:[],insertions:[target.items[1]]});
const nativeAppend=sourceNotices>0;sourceNotices=0;sourceRecord.n=3;targetRecord.n=3;
const second=d.affected({type:'set',target:targetRecord,key:'n',hadKey:true,oldValue:0,value:3});Vue.stop(runner);
process.stdout.write(JSON.stringify({native_append:nativeAppend,target_append:first.includes(owner),native_record:sourceNotices>0,target_record:second.includes(owner)}));""")
        self.assertEqual(result['native_append'],result['target_append'],result)
        self.assertEqual(result['native_record'],result['target_record'],result)
        self.assertFalse(result['native_append'])
        self.assertTrue(result['native_record'])


if __name__=='__main__':unittest.main()
