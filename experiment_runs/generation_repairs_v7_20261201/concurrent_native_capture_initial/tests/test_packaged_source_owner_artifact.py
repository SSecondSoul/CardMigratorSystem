"""The owned-repair package stays inside the standalone system directory."""
from unittest.mock import patch
import unittest
import json
import subprocess
import test_source_owner_artifact as shared
from test_modular_system import PROJECT
from card_migration_system.adapters.engine import verify_engine
import test_source_bound_owner_assembly_v102 as fixtures

PACKAGE=PROJECT/'engine/migration_pipeline/utils/owners'


class PackagedSourceOwnerArtifactTests(shared.SourceOwnerArtifactTests):
    @classmethod
    def setUpClass(cls):
        cls.stage=patch.object(shared,'STAGE',PACKAGE/'artifact.cjs')
        cls.stage.start()

    @classmethod
    def tearDownClass(cls):
        cls.stage.stop()


class OwnerPackageIsolationTests(unittest.TestCase):
    def test_manifest_registers_all_packaged_files_and_no_external_experiment_import_is_resolved(self):
        verified=verify_engine(PROJECT/'engine')
        self.assertFalse(verified['external_repository_required'])
        manifest=json.loads((PROJECT/'engine/MANIFEST.json').read_bytes())
        files=[p for p in PACKAGE.rglob('*') if p.is_file()]
        self.assertEqual(len(files),24)
        self.assertTrue(all(p.relative_to(PROJECT/'engine').as_posix() in manifest['files'] for p in files))
        source,target=fixtures.fixture()
        program='''const fs=require('fs'),path=require('path'),Module=require('module'),p=JSON.parse(fs.readFileSync(0,'utf8'));
const original=Module._resolveFilename,base=path.resolve(p.project)+path.sep;
Module._resolveFilename=function(...args){const resolved=original.apply(this,args);
if(!Module.isBuiltin(resolved)&&!path.resolve(resolved).startsWith(base))throw Error('OUTSIDE_STANDALONE_SYSTEM');return resolved};
const artifact=require(p.artifact),result=artifact.repair(p.source,p.code);
process.stdout.write(JSON.stringify({landed:result.landed,reason:result.reason,production_admission:result.production_admission}));'''
        proc=subprocess.run(['node','-e',program],input=json.dumps(dict(project=str(PROJECT),
            artifact=str(PACKAGE/'artifact.cjs'),source=source,code=target)).encode(),
            capture_output=True,cwd=PROJECT,timeout=90)
        self.assertEqual(proc.returncode,0,proc.stderr.decode('utf8','replace')[:700])
        self.assertTrue(json.loads(proc.stdout)['landed'],proc.stdout.decode('utf8','replace')[:700])

    def test_extracted_runtime_factories_preserve_tested_bodies_without_text_patchers(self):
        script='''const path=require('path'),{createRequire}=require('module'),p=process.argv[1],engine=createRequire(path.join(p,'engine/package.json')),
parser=engine('@babel/parser'),t=engine('@babel/types'),h=engine('./migration_pipeline/utils/source_render_call_semantics.cjs');
(async()=>{const oldRuntime=require(path.join(p,'../experiment_runs/v100_profile_owner_runtime_stage.cjs')),
oldJobs=await import(require('url').pathToFileURL(path.join(p,'../experiment_runs/v96_identity_owner_runtime_stage.mjs'))),
current=require(path.join(p,'engine/migration_pipeline/utils/owners/runtime-library.cjs'));
function body(fn){const expression=parser.parseExpression('('+fn.toString()+')');expression.id=t.identifier('factory');return h.print(h.clean(expression));}
process.stdout.write(JSON.stringify({jobs:body(oldJobs.createSourceOwnerJobs)===body(current.createSourceOwnerJobs),
runtime:body(oldRuntime.createProfileOwnerRuntime)===body(current.createProfileOwnerRuntime)}));})();'''
        proc=subprocess.run(['node','-e',script,str(PROJECT)],capture_output=True,cwd=PROJECT,timeout=30)
        self.assertEqual(proc.returncode,0,proc.stderr.decode('utf8','replace')[:500])
        self.assertEqual(json.loads(proc.stdout),{'jobs':True,'runtime':True})


if __name__=='__main__':
    unittest.main()
