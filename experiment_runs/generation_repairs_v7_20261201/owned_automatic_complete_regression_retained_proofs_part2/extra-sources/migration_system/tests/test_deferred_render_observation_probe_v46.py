"""Public observer capability for default watch errors with native computed.

No production admission, private San API, Data API wrapping or source changes.
The fixture adds a pure derived sum to the earlier frozen error-policy case.
"""
import json
import subprocess
import unittest
from test_modular_system import PROJECT
from card_migration_system.adapters.browser import BrowserEvaluator
from card_migration_system.config import load_settings
from card_migration_system.runtime import profile
from card_migration_system.stages.dom_comparison import compare_dom

STAGE=PROJECT.parent/'experiment_runs/v46_deferred_render_observation_stage.mjs'
RUNNER=PROJECT.parent/'experiment_runs/v27_watch_policy_runner.mjs'


def fixture():
    program=r'''const fs=require('fs'),{pathToFileURL}=require('url'),p=JSON.parse(fs.readFileSync(0,'utf8'));
(async()=>{const base=await import(pathToFileURL(p.runner)),api=await import(pathToFileURL(p.stage));
let source=base.source.replace('watch:{',"computed:{sum(){return this.a.n+this.b.n}},watch:{").replace('{{a.n}}|','{{sum}}|{{a.n}}|');
let code=base.candidate('raw-sync').replace("inited(){this.watch('a',()=>this.onA());this.watch('b',()=>this.onB())}",
"created(){this.__ghost=__createGhost(this,[{field:'a',deep:true,run:()=>this.onA()},{field:'b',deep:true,run:()=>this.onB()}])}")
.replace('initData(){',"computed:{sum(){return this.data.get('a').n+this.data.get('b').n}},initData(){")
.replace('{{a.n}}|','{{sum}}|{{a.n}}|')
.replace("disposed(){if(this.__sourceParentWatchDispose_v1)this.__sourceParentWatchDispose_v1()}","disposed(){this.__ghost.dispose()}")
.replace("const san=require('san');","const __createGhost=("+api.createRootWatchRenderQueue.toString()+");const san=require('san');");
process.stdout.write(JSON.stringify({source,code,scope:api.scope}));})().catch(e=>{console.error(e);process.exitCode=1});'''
    r=subprocess.run(['node','-e',program],cwd=PROJECT/'engine',input=json.dumps({'runner':str(RUNNER),'stage':str(STAGE)}),
        text=True,encoding='utf8',capture_output=True,check=True,timeout=30)
    return json.loads(r.stdout)


class DeferredRenderObservationProbeTests(unittest.TestCase):
    def test_storage_failure_aborts_render_but_preserves_computed_state_for_recovery(self):
        case=fixture()
        self.assertFalse(case['scope']['production_admission'])
        settings=load_settings(project_root=PROJECT,environ={})
        raw=BrowserEvaluator(settings,profile(settings)).evaluate(case['source'],case['code'],{},[
            {'name':'failing-turn','type':'click','selector':'#go'},
            {'name':'recovery-turn','type':'click','selector':'#go'},
        ])
        for side in ('vue','san'):
            self.assertEqual(len(raw[side]['errors']),1,raw[side]['errors'])
            self.assertIn('V27StorageFailure',raw[side]['errors'][0])
        self.assertEqual(len(raw['vue']['snapshots']),3)
        self.assertEqual(len(raw['san']['snapshots']),3)
        for a,b in zip(raw['vue']['snapshots'],raw['san']['snapshots']):
            self.assertEqual(compare_dom(a['dom'],b['dom'])['raw_metric']['distance'],0,a['name'])
        texts=[next(row['text'] for row in snap['styles'] if row['tag']=='p') for snap in raw['san']['snapshots']]
        self.assertEqual(texts[1],texts[0])
        self.assertTrue(texts[2].startswith('4|2|2|1|1|'),texts[2])


if __name__=='__main__':unittest.main()
