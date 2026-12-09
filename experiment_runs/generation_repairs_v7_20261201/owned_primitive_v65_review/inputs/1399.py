"""Existing Target watcher repair with fresh Source/whole-artifact proofs."""
import json
import subprocess
from functools import lru_cache
from pathlib import Path


@lru_cache(maxsize=96)
def source_owned_primitive_watch(code, vue='', *, repair=False):
    fallback={'code':code,'changes':[],'findings':[],'proofs':[],'reviews':[]}
    if not vue or 'watch' not in vue and '__sourcePrimitive' not in code:
        return fallback
    try:
        proc=subprocess.run(['node',str(Path(__file__).with_suffix('.cjs'))],
            input=json.dumps({'source':vue,'code':code,'repair':repair}),
            text=True,encoding='utf8',capture_output=True,check=True,timeout=25)
        value=json.loads(proc.stdout)
        if not isinstance(value,dict):raise ValueError('invalid_primitive_watch_response')
        if not value.get('error') and (not isinstance(value.get('code'),str)
                or any(not isinstance(value.get(k),list) for k in ('changes','findings','proofs','reviews'))):
            raise ValueError('incomplete_primitive_watch_response')
        return {**fallback,**value}
    except (OSError,subprocess.SubprocessError,TypeError,ValueError) as exc:
        return {**fallback,'error':type(exc).__name__}
