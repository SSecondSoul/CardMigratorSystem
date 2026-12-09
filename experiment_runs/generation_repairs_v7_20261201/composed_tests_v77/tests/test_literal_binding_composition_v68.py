"""Bind local repairs to a freshly regenerated existing watcher artifact."""
import json
import subprocess
import unittest
from test_modular_system import PROJECT
from test_literal_prop_style_v66 import SOURCE,TARGET

STAGE=PROJECT.parent/'experiment_runs/v68_literal_binding_composition_stage.cjs'


def run(source,code,repair=False):
    proc=subprocess.run(['node',str(STAGE)],input=json.dumps({'source':source,'code':code,'repair':repair}),
        text=True,encoding='utf8',capture_output=True,check=True,timeout=40)
    return json.loads(proc.stdout)


class LiteralBindingCompositionTests(unittest.TestCase):
    def test_readonly_reports_precise_errors_and_never_overwrites_input(self):
        result=run(SOURCE,TARGET)
        self.assertEqual(result['code'],TARGET)
        self.assertEqual(result['changes'],[])
        self.assertEqual(len(result['findings']),3)
        self.assertTrue(all(p['severity']=='error' and p['message'] for p in result['findings']))
        proposed=run(SOURCE,TARGET,True)
        self.assertIn('source_owned_literal_prop_and_color_binding_v68',proposed['changes'])
        fresh=run(SOURCE,proposed['code'],True)
        self.assertEqual(fresh['code'],proposed['code'])
        self.assertEqual(fresh['findings'],[])

    @classmethod
    def setUpClass(cls):
        base=PROJECT.parent/'experiment_runs/generation_repairs_v7_20261201'
        row=next(r for r in json.loads((base/'before/corpus.json').read_bytes()) if r['sample']['id']=='analytics_dashboard')
        cls.source=(PROJECT.parent/'experiment_runs'/row['batch']/row['sample']['frozen_vue']).read_text(encoding='utf8')
        cls.code=(base/'frontend_v65_closed_remaining_three/analytics_dashboard/candidate.san').read_text(encoding='utf8')

    def test_actual_owned_artifact_rebuilds_before_the_repaired_candidate_is_returned(self):
        readonly=run(self.source,self.code)
        self.assertEqual(readonly['code'],self.code)
        self.assertTrue(readonly['findings'])
        repaired=run(self.source,self.code,True)
        self.assertNotIn('error',repaired,repaired.get('error'))
        self.assertNotEqual(repaired['code'],self.code,repaired['reviews'])
        self.assertIn('createOwnedPrimitiveRenderQueue',repaired['code'])
        self.assertIn('height="{{300}}"',repaired['code'])
        self.assertNotIn("style=\"{= 'background-color:",repaired['code'])
        fresh=run(self.source,repaired['code'],True)
        self.assertEqual(fresh['code'],repaired['code'])
        self.assertEqual(fresh['findings'],[])
        self.assertEqual(fresh['changes'],[])
        self.assertTrue(all(p['owned_runtime_projection_proven'] for p in fresh['proofs']))

    def test_modified_runtime_or_source_is_not_projected_or_overwritten(self):
        for source,code in [
            (self.source,self.code.replace('if(fields.has(change.expr.paths[0].value))','if(true)')),
            (self.source.replace(':height="300"',':height="301"'),self.code),
        ]:
            with self.subTest(changed_source=source!=self.source):
                result=run(source,code,True)
                self.assertEqual(result['code'],code)
                self.assertEqual(result['changes'],[])
                self.assertEqual(result['proofs'],[])
                self.assertTrue(any('unproven_owned_artifact_not_rewritten' in p['reason'] for p in result['reviews']))


if __name__=='__main__':unittest.main()
