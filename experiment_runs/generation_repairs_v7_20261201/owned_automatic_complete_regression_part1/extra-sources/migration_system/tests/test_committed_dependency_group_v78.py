"""Failed renders retain old subscriptions; array identity is not iteration."""
import unittest
from test_modular_system import PROJECT
from test_failed_array_publication_v75 import fixture as previous_fixture
from card_migration_system.adapters.browser import BrowserEvaluator
from card_migration_system.config import load_settings
from card_migration_system.runtime import profile
from card_migration_system.stages.dom_comparison import compare_dom

STAGE=PROJECT.parent/'experiment_runs/v78_committed_dependency_group_stage.mjs'


def fixture(preset=False):
    source,target=previous_fixture(STAGE)
    target=target.replace(",null,[['record']])",",null,()=>[{path:['record'],kind:'value'}])")
    target=target.replace(",null,[['record','notes'],['record','notes','*']])",
        ",null,()=>[{path:['record','notes'],kind:'value'},...(Array.isArray(child.data.get('record').notes)?[{path:['record','notes'],kind:'iterate'},{path:['record','notes'],kind:'length'}]:[])])")
    source=source.replace('<main>','<main><button class="reset" @click="reset">reset</button>')
    target=target.replace('<main>','<main><button class="reset" on-click="reset">reset</button>')
    source=source.replace('methods:{append()',"methods:{reset(){this.record.notes=['reset']},append()")
    target=target.replace('append(){const record',"reset(){this.__records.set(this.data.get('record'),'notes',['reset'])},append(){const record")
    if preset:
        source=source.replace('const record={id:1}', 'const record={id:1,notes:[]}')
        target=target.replace('const record={id:1}', 'const record={id:1,notes:[]}')
    return source,target


class CommittedDependencyTests(unittest.TestCase):
    def exercise(self,preset):
        source,target=fixture(preset)
        settings=load_settings(project_root=PROJECT,environ={})
        raw=BrowserEvaluator(settings,profile(settings)).evaluate(source,target,{},[
            {'name':'first-watch-fails','type':'click','selector':'.append'},
            {'name':'second-append','type':'click','selector':'.append'},
            {'name':'replace-array-recovers','type':'click','selector':'.reset'},
            {'name':'append-after-committed-render','type':'click','selector':'.append'}])
        for side in ('vue','san'):self.assertEqual(len(raw[side]['errors']),1,raw[side]['errors'])
        self.assertEqual(len(raw['vue']['snapshots']),5)
        for a,b in zip(raw['vue']['snapshots'],raw['san']['snapshots']):
            self.assertEqual(compare_dom(a['dom'],b['dom'])['raw_metric']['distance'],0,a['name'])
        actual=[sum(row['tag']=='li' for row in snap['styles']) for snap in raw['san']['snapshots']]
        self.assertEqual(actual,[0,0,2 if preset else 0,1,2])

    def test_new_array_after_failed_render_does_not_add_uncommitted_iteration_subscription(self):self.exercise(False)

    def test_previously_observed_array_iteration_can_recover_on_the_next_append(self):self.exercise(True)


if __name__=='__main__':unittest.main()
