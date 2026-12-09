"""Complete artifact proof before erasing any private key helper or directive."""
import json
import subprocess
import unittest
from test_modular_system import PROJECT
import test_singleton_key_compiler_staging_v40 as compiler

STAGE=PROJECT.parent/'experiment_runs/v41_key_artifact_roundtrip.mjs'


def prepare(source,code):
    program=r'''const fs=require('fs'),{pathToFileURL}=require('url'),p=JSON.parse(fs.readFileSync(0,'utf8'));
(async()=>{const api=await import(pathToFileURL(p.stage));process.stdout.write(JSON.stringify(api.prepareSingletonKeyArtifact(p.source,p.code,require)));})().catch(e=>{console.error(e);process.exitCode=1});'''
    p=subprocess.run(['node','-e',program],cwd=PROJECT/'engine',input=json.dumps(dict(source=source,code=code,stage=str(STAGE))),
        text=True,encoding='utf8',capture_output=True,check=True,timeout=30)
    return json.loads(p.stdout)


class KeyArtifactRoundtripStageTests(unittest.TestCase):
    PRODUCTION_ADMISSION=False
    def test_exact_artifact_is_prepared_without_changing_ordinary_methods(self):
        compiled=compiler.propose(compiler.SOURCE,compiler.PLAIN)['code']
        result=prepare(compiler.SOURCE,compiled)
        self.assertTrue(result['ownership_proven'])
        self.assertTrue(result['applied']);self.assertEqual(result['production_admission'],self.PRODUCTION_ADMISSION)
        self.assertIn('key="{{keyValue}}"',result['code'])
        self.assertIn("advance(){const index=this.data.get('index')+1;",result['code'])
        self.assertEqual(compiler.propose(compiler.SOURCE,result['code'])['proofs'][0]['names'],result['names'])

    def test_mutated_helper_getter_loop_or_escaped_private_binding_is_not_stripped(self):
        compiled=compiler.propose(compiler.SOURCE,compiler.PLAIN)
        names=compiled['proofs'][0]['names'];code=compiled['code']
        cases=[code.replace("return 'null'","return 'wrong'"),
            code.replace("String(value)","String(value)+'extra'"),
            code.replace(names['item']+'.key',names['item']+'.other'),
            code.replace('advance(){','leak(){return '+names['objects']+'},advance(){'),
            code.replace("this.data.get('keyValue')","this.data.get('index')")]
        for target in cases:
            with self.subTest(target=target[:60]):
                result=prepare(compiler.SOURCE,target)
                self.assertFalse(result['ownership_proven']);self.assertEqual(result['code'],target)

    def test_source_change_cannot_borrow_an_old_artifact_witness(self):
        compiled=compiler.propose(compiler.SOURCE,compiler.PLAIN)['code']
        changed=compiler.SOURCE.replace(':key="keyValue"',':key="index"')
        self.assertFalse(prepare(changed,compiled)['ownership_proven'])

    def test_script_directive_prologue_survives_emission_and_preparation(self):
        target=compiler.PLAIN.replace('<script>', '<script>"use strict";')
        result=compiler.propose(compiler.SOURCE,target)
        self.assertTrue(result['edits'])
        self.assertIn('<script>"use strict";',result['code'])
        self.assertTrue(prepare(compiler.SOURCE,result['code'])['ownership_proven'])

    def test_actual_frozen_stateful_form_artifact_has_the_same_complete_roundtrip(self):
        root=PROJECT.parent/'experiment_runs/generation_repairs_v7_20261201'
        row=next(r for r in json.loads((root/'before/corpus.json').read_bytes()) if r['sample']['id']=='TaskManager')
        source=(PROJECT.parent/'experiment_runs'/row['batch']/row['sample']['frozen_vue']).read_text(encoding='utf8')
        code=(root/'frontend_v36_remaining_three/TaskManager/candidate.san').read_text(encoding='utf8')
        compiled=compiler.propose(source,code)
        self.assertEqual(len(compiled['proofs']),1)
        restored=prepare(source,compiled['code'])
        self.assertTrue(restored['ownership_proven'])
        self.assertIn('key="{{editingTask?editingTask.id:\'new-task\'}}"',restored['code'])


if __name__=='__main__':unittest.main()
