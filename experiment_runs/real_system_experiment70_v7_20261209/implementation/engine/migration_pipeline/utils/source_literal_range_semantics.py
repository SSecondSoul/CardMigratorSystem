"""Source-bound literal numeric iteration; no Source component compilation."""
import json
import subprocess
from functools import lru_cache
from pathlib import Path


@lru_cache(maxsize=96)
def source_literal_range_semantics(code, vue='', *, repair=False):
    fallback = {'code': code, 'changes': [], 'findings': [], 'proofs': [], 'reviews': []}
    if not vue:
        return fallback
    try:
        proc = subprocess.run(['node', str(Path(__file__).with_suffix('.cjs'))],
            input=json.dumps({'source': vue, 'code': code, 'repair': repair}),
            text=True, encoding='utf-8', capture_output=True, check=True, timeout=15)
        result = json.loads(proc.stdout)
        return {**fallback, **result} if isinstance(result, dict) else {**fallback, 'error': 'invalid_range_analysis'}
    except (OSError, subprocess.SubprocessError, TypeError, ValueError) as exc:
        return {**fallback, 'error': type(exc).__name__}
