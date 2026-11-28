import json,subprocess
from pathlib import Path
from analyze_coverage import RUNS
case=RUNS/'composed_v11_followup_verified_replay_20261120/MonitoringDashboard'
p=subprocess.run(['node',str(Path(__file__).with_suffix('.cjs'))],input=json.dumps({
 'engine':str(RUNS.parent/'migration_system/engine'),'source':(case/'source.vue').read_text(encoding='utf-8'),
 'code':(case/'effective.san').read_text(encoding='utf-8')}).encode(),capture_output=True,timeout=30,check=True)
for line in p.stdout.splitlines():
 r=json.loads(line);r['height']={k:v for k,v in (r.get('height') or {}).items() if k in ('type','key','value')}
 print(json.dumps(r,ensure_ascii=True))
