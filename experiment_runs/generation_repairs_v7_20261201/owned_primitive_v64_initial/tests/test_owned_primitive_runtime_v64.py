"""Owned runtime projection does not waive changed business code or store uses."""
import json
import subprocess
import unittest
from unittest.mock import patch
from test_modular_system import PROJECT
from test_primitive_watch_registration_staging_v43 import SOURCE,TARGET
import test_native_primitive_render_queue_v53 as fault_controls


def node(action,payload=None):
    script=r'''const fs=require('fs'),{pathToFileURL}=require('url'),p=JSON.parse(fs.readFileSync(0,'utf8'));
(async()=>{const api=await import(pathToFileURL(p.stage));let result;
if(p.action==='compile')result=api.compileOwnedPrimitive(p.source,p.code,require);
else if(p.action==='inspect')result=api.inspectOwnedPrimitive(p.source,p.code,require);
else if(p.action==='helper')result=api.createOwnedPrimitiveRenderQueue.toString();
else if(p.action==='bounded'){
 const values={noise:0,visible:0},listeners=[];let fireCount=0;
 const c={data:{get:k=>values[k],listen:fn=>listeners.push(fn),unlisten:fn=>listeners.splice(listeners.indexOf(fn),1),fire(change){fireCount++;for(const fn of listeners)fn(change)}}};
 const q=api.createOwnedPrimitiveRenderQueue(c,[],['visible']);q.start();
 const fire=name=>c.data.fire({type:1,expr:{type:4,paths:[{type:1,value:name}]},value:values[name]});
 for(let i=0;i<1000;i++){values.noise=i;fire('noise')}await Promise.resolve();
 values.visible=1;fire('visible');await Promise.resolve();q.dispose();result={fire_count:fireCount,listeners_after_dispose:listeners.length};
}process.stdout.write(JSON.stringify(result));})().catch(e=>{console.error(e);process.exitCode=1});'''
    proc=subprocess.run(['node','-e',script],cwd=PROJECT/'engine',input=json.dumps({'action':action,
        'stage':str(PROJECT.parent/'experiment_runs/v64_owned_primitive_runtime_stage.mjs'),**(payload or {})}),
        text=True,encoding='utf8',capture_output=True,check=True,timeout=40)
    return json.loads(proc.stdout)


def propose(source,code,action='compile'):return node(action,{'source':source,'code':code})


class OwnedPrimitiveArtifactTests(unittest.TestCase):
    def test_whole_artifact_regenerates_before_a_projection_is_returned(self):
        candidate=propose(SOURCE,TARGET)
        self.assertTrue(candidate['eligible'],candidate.get('reason'))
        checked=propose(SOURCE,candidate['code'],'inspect')
        self.assertTrue(checked['landed'],checked.get('reason'))
        self.assertEqual(checked['projection'],TARGET)
        self.assertFalse(checked['production_admission'])
        self.assertFalse(checked['ignored_unproven_instance_escapes'])

    def test_changed_observer_filter_callbacks_and_disposal_are_not_projected(self):
        candidate=propose(SOURCE,TARGET)['code']
        for bad in (candidate.replace('if(fields.has(change.expr.paths[0].value))','if(true)'),
                    candidate.replace('q.enqueue(0)','q.enqueue(1)'),
                    candidate.replace('component.data.unlisten(observe)','void observe'),
                    candidate.replace('previous[index]=current;row.run(current,old)','row.run(current,old);previous[index]=current')):
            self.assertNotEqual(bad,candidate)
            checked=propose(SOURCE,bad,'inspect')
            self.assertFalse(checked['landed'])
            self.assertEqual(checked['internal_store_proofs'],[])

    def test_irrelevant_writes_do_not_accumulate_a_parked_render_log(self):
        result=node('bounded')
        self.assertEqual(result['fire_count'],1002)
        self.assertEqual(result['listeners_after_dispose'],0)

    def test_actual_private_store_proofs_bind_raw_body_hash_offsets_and_whole_artifact(self):
        root=PROJECT.parent/'experiment_runs/generation_repairs_v7_20261201'
        row=next(r for r in json.loads((root/'before/corpus.json').read_bytes()) if r['sample']['id']=='analytics_dashboard')
        source=(PROJECT.parent/'experiment_runs'/row['batch']/row['sample']['frozen_vue']).read_text(encoding='utf8')
        code=(root/'frontend_v62_remaining_three/analytics_dashboard/candidate.san').read_text(encoding='utf8')
        candidate=propose(source,code)
        self.assertTrue(candidate['eligible'],candidate.get('reason'))
        checked=propose(source,candidate['code'],'inspect')
        self.assertTrue(checked['landed'],checked.get('reason'))
        self.assertEqual(checked['projection'],code)
        proofs=checked['internal_store_proofs']
        self.assertEqual({(p['field'],p['name']) for p in proofs},{('dataCache','loadChartData'),('dataCache','manualRefresh'),
            ('dataCache','autoRefresh'),('eventHistory','addEventToHistory')})
        self.assertTrue(all(p['owned_runtime_artifact_sha256']==checked['artifact_sha256'] for p in proofs))
        self.assertTrue(all(p['owned_runtime_projection_proven'] and p['target_body_utf8_offset']>0 for p in proofs))
        # A changed cache method is not hidden by projecting only the owned
        # watcher runtime. The fresh private-store classifier must reject it.
        bad=code.replace('loadChartData(){','loadChartData(){')
        # Locate an existing literal storage key without assuming quote spelling.
        needle='dataCache'
        self.assertIn(needle,code)
        extra=code.replace('module.exports=san.defineComponent({',
            'module.exports=san.defineComponent({extraRead(){return this.data.get("dataCache")},',1)
        altered=propose(source,extra)
        if altered['eligible']:
            refused=propose(source,altered['code'],'inspect')
            self.assertTrue(refused['landed'],refused.get('reason'))
            self.assertFalse(any(p['field']=='dataCache' for p in refused['internal_store_proofs']))
        else:self.assertFalse(altered['eligible'])


_fixture=fault_controls.fixture
def owned_fixture(start_before_watches=False):
    source,target,scope=_fixture(start_before_watches)
    helper=node('helper')
    # The fault fixture is a harness-owned runtime instrument, not a bypass of
    # the production Source AST owner/native-binding checks.
    start=target.index('const __createQueue=(')+len('const __createQueue=(')
    end=target.index(");const san=require('san');",start)
    return source,target[:start]+helper+target[end:],scope


class OwnedPrimitiveFaultControls(fault_controls.NativePrimitiveRenderQueueTests):
    @classmethod
    def setUpClass(cls):
        cls.replacement=patch.object(fault_controls,'fixture',owned_fixture)
        cls.replacement.start()

    @classmethod
    def tearDownClass(cls):cls.replacement.stop()


if __name__=='__main__':unittest.main()
