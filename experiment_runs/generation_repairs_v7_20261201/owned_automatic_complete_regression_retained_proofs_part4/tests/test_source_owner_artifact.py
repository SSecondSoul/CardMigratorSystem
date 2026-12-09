"""Reentry must regenerate an owned repair without embedding an old component."""
import json
import subprocess
import unittest
from test_modular_system import PROJECT
import test_source_bound_owner_assembly_v102 as fixtures
from test_identity_readonly_cache_v95 import actual

STAGE=PROJECT.parent/'experiment_runs/source_owner_artifact.cjs'


def run(source,code,repair=False):
    proc=subprocess.run(['node',str(STAGE)],input=json.dumps(dict(source=source,code=code,repair=repair)).encode(),
        capture_output=True,cwd=PROJECT,timeout=120)
    if proc.returncode:
        raise AssertionError(proc.stdout.decode('utf8','replace')[:600]+proc.stderr.decode('utf8','replace')[:300])
    return json.loads(proc.stdout)


class SourceOwnerArtifactTests(unittest.TestCase):
    def test_complete_repair_can_reenter_in_a_fresh_process_without_an_embedded_old_component(self):
        source,target=fixtures.fixture()
        proposal=run(source,target,True)
        self.assertTrue(proposal['landed'],proposal.get('reason'))
        self.assertTrue(proposal['whole_owned_artifact_regenerated'])
        self.assertFalse(proposal['diagnostic_waiver_allowed'])
        self.assertFalse(proposal['production_admission'])
        self.assertNotIn('__sourceOwners_',proposal['projection'])
        self.assertNotIn('original_component',proposal['code'])
        fresh=run(source,proposal['code'])
        self.assertTrue(fresh['landed'],fresh.get('reason'))
        self.assertEqual(fresh['code'],proposal['code'])
        self.assertEqual(fresh['projection_sha256'],proposal['projection_sha256'])
        self.assertEqual(run(source,proposal['code'],True)['code'],proposal['code'])

    def test_actual_registered_owners_have_complete_regeneration_not_a_marker_waiver(self):
        for sample,owners in [('TaskManager',6),('MonitoringDashboard',8)]:
            with self.subTest(sample=sample):
                source,target=actual(sample)
                proposal=run(source,target,True)
                self.assertTrue(proposal['landed'],proposal.get('reason'))
                self.assertEqual(proposal['owners'],owners)
                self.assertTrue(proposal['source_watch_effects_bound'])
                self.assertTrue(run(source,proposal['code'])['landed'])

    def test_runtime_and_source_callback_mutations_are_not_projected_or_repaired_away(self):
        source,target=fixtures.fixture()
        proposal=fixtures.assemble(source,target)
        self.assertTrue(proposal['eligible'],proposal.get('error'))
        self.assertIn('count>100',proposal['code'])
        altered=proposal['code'].replace('count>100','count>101')
        result=run(source,altered,True)
        self.assertFalse(result['landed'])
        self.assertEqual(result['code'],altered)
        self.assertEqual(result['reason'],'owner_artifact_complete_regeneration_mismatch')
        different=source.replace('done=!this.rows[0].done','done=true')
        self.assertNotEqual(different,source)
        self.assertFalse(run(different,proposal['code'])['landed'])

    def test_marker_only_and_private_runtime_escape_do_not_gain_an_inspection_proof(self):
        source,target=fixtures.fixture()
        fake=target.replace('<script>','<script>/* __sourceOwners_fake */')
        self.assertFalse(run(source,fake)['landed'])
        self.assertEqual(run(source,fake,True)['code'],fake)
        proposal=fixtures.assemble(source,target)
        escaped=proposal['code'].replace('compiled(){','compiled(){window.escaped=this.'+proposal['namespace']+';',1)
        self.assertFalse(run(source,escaped)['landed'])


if __name__=='__main__':
    unittest.main()
