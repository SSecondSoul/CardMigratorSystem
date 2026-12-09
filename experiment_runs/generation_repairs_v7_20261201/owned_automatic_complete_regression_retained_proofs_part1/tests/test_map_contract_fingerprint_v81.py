"""New map witnesses cannot authorize public-helper drift or replace v16."""
import json
import subprocess
import unittest
from test_modular_system import PROJECT
from test_readonly_map_omission_v76 import SOURCE,TARGET

CORE=PROJECT/'engine/migration_pipeline/utils/source_existing_computed_semantics.cjs'


def run(source,code,repair=True):
    script="const p=JSON.parse(require('fs').readFileSync(0,'utf8'));process.stdout.write(JSON.stringify(require(process.argv[1]).run(p.source,p.code,p.repair)))"
    proc=subprocess.run(['node','-e',script,str(CORE)],input=json.dumps(dict(source=source,code=code,repair=repair)),
        capture_output=True,text=True,encoding='utf8',check=True,timeout=35)
    return json.loads(proc.stdout)


class MapFingerprintTests(unittest.TestCase):
    def fixture(self):
        source=SOURCE.replace('rows:[2,4]','rows:[2,4],scale:10').replace('return i*10','return i*this.scale')
        target=TARGET.replace('rows:[2,4]','rows:[2,4],scale:10').replace('getX(i){return i*10}',
            'getX(i,explicitScale){return i*explicitScale}')
        proposal=run(source,target)
        self.assertTrue(proposal['edits'],proposal['reviews'])
        return source,proposal['code']

    def test_landed_proof_records_the_exact_unmodified_existing_helper_bindings(self):
        source,code=self.fixture();check=run(source,code)
        proof=next(p for p in check['proofs'] if p['landed'])
        self.assertEqual(proof['contract'],'source_owned_map_projection_getter_v81')
        self.assertEqual(len(proof['target_helper_bindings_sha256']),64)
        self.assertFalse(proof['public_methods_changed'])
        self.assertIn('getX(i,explicitScale){return i*explicitScale}',code)
        self.assertEqual(check['code'],code)

    def test_equivalent_relabelled_helper_is_not_silently_accepted_under_the_old_fingerprint(self):
        source,code=self.fixture()
        changed=code.replace('getX(i,explicitScale){return i*explicitScale}',
            'getX(i,otherScale){return i*otherScale}')
        self.assertNotEqual(changed,code)
        check=run(source,changed)
        self.assertEqual(check['edits'],[])
        self.assertEqual(check['code'],changed)
        self.assertIn('source_existing_readonly_computed_repair_drift',{r['code'] for r in check['findings']})

    def test_marker_text_does_not_authorize_a_changed_helper_computation(self):
        source,code=self.fixture()
        changed=code.replace('return i*explicitScale','return i+explicitScale')
        check=run(source,changed)
        self.assertEqual(check['edits'],[])
        self.assertFalse(any(p['landed'] for p in check['proofs']))
        self.assertIn('source_existing_readonly_computed_repair_drift',{r['code'] for r in check['findings']})


if __name__=='__main__':unittest.main()
