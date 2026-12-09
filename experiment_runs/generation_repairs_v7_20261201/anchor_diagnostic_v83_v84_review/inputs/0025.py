"""A normal root-render anchor must not release an independently parked child."""
import json
import unittest
from test_committed_dependency_group_v78 import fixture as original_fixture
from test_source_template_dependencies_v80 import compile_profiles,runtime_helper
from test_source_render_anchors_v83 import analyze
from card_migration_system.adapters.browser import BrowserEvaluator
from card_migration_system.config import load_settings
from card_migration_system.runtime import profile
from card_migration_system.stages.dom_comparison import compare_dom
from test_modular_system import PROJECT


def fixture():
    source,target=original_fixture(False)
    source=source.replace('<main>','<main><div class="stats"><i v-for="count in summary">{{count}}</i></div>')
    target=target.replace('<main>','<main><div class="stats"><i s-for="count in summary">{{count}}</i></div>')
    source=source.replace('return {record,rows:[record]}','return {record,rows:[record],summary:[]}')
    target=target.replace('return {record,rows:[record]}','return {record,rows:[record],summary:[]}')
    source=source.replace("handler(){localStorage.setItem('v75','x')}","handler(){this.update();localStorage.setItem('v75','x')}")
    target=target.replace("run:()=>localStorage.setItem('v75','x')","run:()=>{this.update();localStorage.setItem('v75','x')}")
    source=source.replace('methods:{reset(){','methods:{update(){this.summary=[this.record.notes.length]},reset(){')
    target=target.replace('reset(){this.__records',"update(){this.data.set('summary',[this.data.get('record').notes.length])},reset(){this.__records")
    profiles=compile_profiles(source)['owners'];root=next(row for row in profiles if row['path']=='parent');child=next(row for row in profiles if row['path']!='parent')
    if not all(row['eligible'] for row in profiles):raise AssertionError(profiles)
    target=target.replace("()=>[{path:['record'],kind:'value'}]",'()=>__sourceProfile(this,'+json.dumps(root['plan'])+')')
    target=target.replace("()=>[{path:['record','notes'],kind:'value'},...(Array.isArray(child.data.get('record').notes)?[{path:['record','notes'],kind:'iterate'},{path:['record','notes'],kind:'length'}]:[])]",
        '()=>__sourceProfile(child,'+json.dumps(child['plan'])+')')
    target=target.replace("const san=require('san'),",'const __sourceProfile=('+runtime_helper()+");const san=require('san'),")
    return source,target


class RenderAnchorCompositionTests(unittest.TestCase):
    def test_transitive_root_anchor_after_recovery_does_not_flush_the_childs_uncommitted_subscription(self):
        source,target=fixture();proof=analyze(source,target)
        self.assertNotIn('error',proof,proof.get('error'))
        self.assertEqual(proof['watchers'][0]['render_anchors'],['summary'])
        settings=load_settings(project_root=PROJECT,environ={})
        raw=BrowserEvaluator(settings,profile(settings)).evaluate(source,target,{},[
            {'name':'callback-fails-after-summary-write','type':'click','selector':'.append'},
            {'name':'root-recovers-child-still-parked','type':'click','selector':'.append'},
            {'name':'replace-array-releases-both','type':'click','selector':'.reset'}])
        for side in ('vue','san'):self.assertEqual(len(raw[side]['errors']),1,raw[side]['errors'])
        for a,b in zip(raw['vue']['snapshots'],raw['san']['snapshots']):
            self.assertEqual(compare_dom(a['dom'],b['dom'])['raw_metric']['distance'],0,a['name'])
        second=raw['san']['snapshots'][2]
        self.assertIn('#text:2',str(second['dom']))
        self.assertEqual(sum(row['tag']=='li' for row in second['styles']),0)
        self.assertEqual(sum(row['tag']=='li' for row in raw['san']['snapshots'][-1]['styles']),1)


if __name__=='__main__':unittest.main()
