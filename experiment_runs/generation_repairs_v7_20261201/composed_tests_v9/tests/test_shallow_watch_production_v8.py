"""Full production repair, inspection and browser behavior for shallow watches."""
import unittest
from test_semantic_comparison_v1 import inspect
from test_shallow_watch_source_plan_staging_v7 import SOURCE, TARGET
from test_modular_system import PROJECT
from card_migration_system.adapters.browser import BrowserEvaluator
from card_migration_system.config import load_settings
from card_migration_system.runtime import profile
from card_migration_system.stages.dom_comparison import compare_dom

RULE='restored_source_primitive_shallow_watch_group_v8'


class ShallowWatchProductionTests(unittest.TestCase):
    def test_entire_scaffold_is_required_and_preserved_by_other_repairs(self):
        raw=inspect(SOURCE,TARGET)
        self.assertEqual(raw['code'],TARGET)
        self.assertIn('source_dynamic_assignment_unproven',[r['code'] for r in raw['findings']])
        repaired=inspect(SOURCE,TARGET,True)
        self.assertIn(RULE,repaired['changes'])
        checked=inspect(SOURCE,repaired['code'])
        self.assertNotIn('source_dynamic_assignment_unproven',[r['code'] for r in checked['findings']])
        self.assertNotIn('source_shallow_watch_not_landed',[r['code'] for r in checked['findings']])
        self.assertEqual(inspect(SOURCE,repaired['code'],True)['code'],repaired['code'])
        proofs=checked['watcher_contracts']
        self.assertTrue(any(p.get('contract')=='source_internal_primitive_shallow_watch_v1' for p in proofs))
        for wrong in [repaired['code'].replace('queue.push(index)','queue.unshift(index)'),
            repaired['code'].replace('previous[0] = current','previous[0] = 9'),
            repaired['code'].replace('this.__sourceShallowWatchDispose_v7();','')]:
            bad=inspect(SOURCE,wrong)
            self.assertIn('source_dynamic_assignment_unproven',[r['code'] for r in bad['findings']],wrong)

    def test_changed_callback_or_nonprimitive_write_is_not_repaired_or_waived(self):
        for source,code in [(SOURCE,TARGET.replace("set('flag',false)","set('flag',true)")),
            (SOURCE.replace("assign('value',1)","assign('value',{})"),TARGET),
            (SOURCE.replace('created(){','mounted(){this.flag=true},created(){'),TARGET)]:
            result=inspect(source,code,True)
            self.assertNotIn(RULE,result['changes'])
            self.assertIn('source_dynamic_assignment_unproven',[r['code'] for r in inspect(source,result['code'])['findings']])

    def test_native_event_proof_does_not_admit_extra_receiver_mutation_or_other_calls(self):
        source=SOURCE.replace('<b>','<select @change="change"><option>x</option></select><b>').replace(
            "created(){this.assign('value',1)},",'').replace('methods:{',
            "methods:{change(event){this.assign('value',event.target.value)},")
        code=TARGET.replace("this.data.set('value',1);",'').replace('assign(key,value){',
            "change(event){this.data.set('value',event.target.value)},assign(key,value){")
        self.assertIn(RULE,inspect(source,code,True)['changes'])
        for wrong in [source.replace('change(event){',"change(event){Object.defineProperty(event,'target',{value:{value:{}}});"),
            source.replace('methods:{','methods:{other(event){this.change(event)},'),
            source.replace('<b>', '<button @click="change(other)">bad</button><b>',1)]:
            self.assertNotIn(RULE,inspect(wrong,code,True)['changes'])

    def test_native_scheduler_dependency_cannot_be_shadowed_or_mutated(self):
        for source,code in [(SOURCE.replace('module.exports=',"Promise.resolve=()=>other;module.exports="),TARGET),
            (SOURCE.replace('module.exports=',"Math.abs=other;module.exports="),TARGET),
            (SOURCE.replace('created(){','created(){Promise.resolve();'),TARGET),
            (SOURCE,TARGET.replace('const san=',"Promise.resolve=other;const san="))]:
            self.assertNotIn(RULE,inspect(source,code,True)['changes'])

    def test_coalescing_uses_latest_primitive_and_preserves_source_created_effects(self):
        template='<main><b>{{flag}}</b><button @click="flip">flip</button><button @click="advance">next</button></main>'
        source=SOURCE.replace('<b>{{flag}}</b>',template).replace('methods:{',
            "methods:{flip(){this.assign('flag',true);this.assign('value',2);this.assign('value',1)},advance(){this.assign('value',2)},")
        code=TARGET.replace('<b>{{flag}}</b>',template.replace('@click','on-click')).replace('assign(key,value){',
            "flip(){this.data.set('flag',true);this.data.set('value',2);this.data.set('value',1)},advance(){this.data.set('value',2)},assign(key,value){")
        result=inspect(source,code,True)
        self.assertIn(RULE,result['changes'])
        settings=load_settings(project_root=PROJECT,environ={})
        raw=BrowserEvaluator(settings,profile(settings)).evaluate(source,result['code'],{},[
            {'name':'coalesced-back-to-old','type':'click','selector':'button:first-of-type'},
            {'name':'new-value','type':'click','selector':'button:last-of-type'}])
        def labels(n):
            return [n.get('label','')]+[label for c in n.get('children',[]) for label in labels(c)]
        for side in ('vue','san'):
            self.assertEqual(raw[side]['errors'],[])
            texts=[labels(s['dom']) for s in raw[side]['snapshots']]
            self.assertEqual([next(x for x in row if x in ['#text:true','#text:false']) for row in texts],
                ['#text:false','#text:true','#text:false'])
        for a,b in zip(raw['vue']['snapshots'],raw['san']['snapshots']):
            self.assertEqual(compare_dom(a['dom'],b['dom'],raw.get('comparison_policy'))['metric']['distance'],0)


if __name__=='__main__':unittest.main()
