"""Read-only compact diagnostics for paired-clock staging; no core edits."""
import json
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'migration_system/tests'))
from test_paired_runtime_inputs_v69 import evaluate,SOURCE,TARGET
from card_migration_system.stages.dom_comparison import compare_dom

raw=evaluate(SOURCE,TARGET)
print(json.dumps({'vue':{'clock':raw['vue']['runtime_inputs'],'dom':raw['vue']['snapshots'][0]['dom'],'errors':raw['vue']['errors']},
    'san':{'clock':raw['san']['runtime_inputs'],'dom':raw['san']['snapshots'][0]['dom'],'errors':raw['san']['errors']},
    'difference':compare_dom(raw['vue']['snapshots'][0]['dom'],raw['san']['snapshots'][0]['dom'])['raw_differences']},ensure_ascii=True))
