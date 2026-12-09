"""Source-owned typed child literals and exact single-color bindings."""
import json
import subprocess
from functools import lru_cache
from pathlib import Path


@lru_cache(maxsize=96)
def source_literal_binding_semantics(code, vue='', *, repair=False):
    fallback = {'code': code, 'changes': [], 'findings': [], 'proofs': [], 'reviews': []}
    if not vue:
        return fallback
    try:
        proc = subprocess.run(['node', str(Path(__file__).with_suffix('.cjs'))],
            input=json.dumps({'source': vue, 'code': code, 'repair': repair}),
            text=True, encoding='utf-8', capture_output=True, check=True, timeout=35)
        result = json.loads(proc.stdout)
        if not isinstance(result, dict) or any(not isinstance(result.get(name), list)
                for name in ('changes', 'findings', 'proofs', 'reviews')) or not isinstance(result.get('code'), str):
            return {**fallback, 'error': 'invalid_literal_binding_analysis'}
        return {**fallback, **result}
    except (OSError, subprocess.SubprocessError, TypeError, ValueError) as exc:
        return {**fallback, 'error': type(exc).__name__}
