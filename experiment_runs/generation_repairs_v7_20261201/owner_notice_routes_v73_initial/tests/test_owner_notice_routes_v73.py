"""Infer notification routes from owners, not component names or manual config."""
import json
import subprocess
import unittest
from test_modular_system import PROJECT

STAGE=PROJECT.parent/'experiment_runs/v73_owner_notice_routes_stage.cjs'


def plan(**payload):
    proc=subprocess.run(['node',str(STAGE)],input=json.dumps(payload),text=True,encoding='utf8',capture_output=True,check=True,timeout=25)
    return json.loads(proc.stdout)


class OwnerNoticeRoutesTests(unittest.TestCase):
    def test_parent_passes_records_while_only_child_owns_the_comments_loop(self):
        parent=plan(template='<main><row-card s-for="row,i in rows trackby row.id" record="{{row}}"/><detail-card record="{{selected}}"/></main>',tags=['row-card','detail-card'])
        child=plan(template='<section><p>{{record.completed}}</p><li s-for="note in record.comments">{{note}}</li></section>',tags=[])
        self.assertTrue(parent['eligible'],parent)
        self.assertTrue(child['eligible'],child)
        self.assertEqual([p['path'] for p in parent['loops']],[['rows']])
        self.assertEqual([p['path'] for p in parent['component_props']],[['rows','*'],['selected']])
        self.assertEqual([p['path'] for p in child['loops']],[['record','comments']])

    def test_same_array_owner_loop_and_ancestor_prop_conflicts_are_not_admitted(self):
        for template,tags in [
            ('<main><child record="{{record}}"/><li s-for="n in record.comments">{{n}}</li></main>',['child']),
            ('<main><child items="{{items}}"/><li s-for="n in items">{{n}}</li></main>',['child']),
            ('<main><section s-for="row in rows"><child record="{{row}}"/><li s-for="note in row.comments">{{note}}</li></section></main>',['child']),
        ]:
            with self.subTest(template=template):
                result=plan(template=template,tags=tags)
                self.assertFalse(result['eligible'])
                self.assertTrue(result['conflicts'])

    def test_unknown_loop_scope_or_dynamic_component_does_not_get_a_fallback(self):
        for template in ('<main><li s-for="x in getRows()">{{x}}</li></main>',
                         '<main><component is="which"/></main>'):
            result=plan(template=template,tags=[])
            self.assertFalse(result['eligible'])
            self.assertTrue(result.get('reason'))

    def test_actual_remaining_components_get_owner_fields_and_routes_without_name_branches(self):
        base=PROJECT.parent/'experiment_runs/generation_repairs_v7_20261201';corpus=json.loads((base/'before/corpus.json').read_bytes())
        for sample,count in [('TaskManager',6),('MonitoringDashboard',8)]:
            row=next(r for r in corpus if r['sample']['id']==sample)
            source=(PROJECT.parent/'experiment_runs'/row['batch']/row['sample']['frozen_vue']).read_text(encoding='utf8')
            code=(base/'frontend_v68_remaining_three'/sample/'candidate.san').read_text(encoding='utf8')
            result=plan(source=source,code=code)
            self.assertEqual(len(result['owners']),count,result['reviews'])
            self.assertTrue(result['eligible'],result['owners'])
            self.assertFalse(result['production_admission'])
            self.assertFalse(result['source_mutation_emitter_implemented'])
            self.assertTrue(all(p['registered_owner_pair_proven'] for p in result['owners']))
        implementation=STAGE.read_text(encoding='utf8')
        self.assertNotIn('TaskManager',implementation)
        self.assertNotIn('MonitoringDashboard',implementation)


if __name__=='__main__':unittest.main()
