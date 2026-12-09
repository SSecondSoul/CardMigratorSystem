"""Compact raw DOM diagnostics; no generated files or code writes."""
import json
import sys
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'migration_system/tests'))
from test_owned_record_notices_v71 import OwnedRecordNoticesTests,BrowserEvaluator,compare_dom
original=BrowserEvaluator.evaluate;captures=[]


def observe(self,*args,**kwargs):
    result=original(self,*args,**kwargs);captures.append(result);return result


with patch.object(BrowserEvaluator,'evaluate',observe):
    try:OwnedRecordNoticesTests().exercise_browser(missing=True)
    except AssertionError:pass
for raw in captures:
    for a,b in zip(raw['vue']['snapshots'],raw['san']['snapshots']):
        result=compare_dom(a['dom'],b['dom'])
        print(json.dumps({'snapshot':a['name'],'distance':result['raw_metric']['distance'],'differences':result['raw_differences'][:8],
            'vue_li':len([r for r in a['styles'] if r['tag']=='li']),'san_li':len([r for r in b['styles'] if r['tag']=='li'])},ensure_ascii=True))
