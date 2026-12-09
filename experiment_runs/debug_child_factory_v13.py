"""Read-only stage probe; no model/database or artifact mutation."""
import json
import subprocess
import sys
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT/'migration_system/src'),str(ROOT/'migration_system/tests')]
from test_child_factory_bootstrap_staging_v13 import SOURCE,TARGET,STAGE,PROJECT

program=r'''const fs=require('fs'),p=JSON.parse(fs.readFileSync(0,'utf8'));
let s=fs.readFileSync(p.stage,'utf8').replaceAll('continue;','{console.error("guard",new Error().stack.split("\\n")[1]?.slice(-100));continue;}')
  .replace('}catch{return [];}','}catch(e){throw e;}');
import('data:text/javascript;base64,'+Buffer.from(s).toString('base64')).then(m=>console.log(m.childFactoryBootstrapEdits(p.source,p.code,require)))
  .catch(e=>console.error(e.name,e.message));'''
r=subprocess.run(['node','-e',program],cwd=PROJECT/'engine',
    input=json.dumps(dict(stage=str(STAGE),source=SOURCE,code=TARGET)),text=True,encoding='utf-8',capture_output=True,timeout=40)
print(r.stdout)
print(r.stderr)
