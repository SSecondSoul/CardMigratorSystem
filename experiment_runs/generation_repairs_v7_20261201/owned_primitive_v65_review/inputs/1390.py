"""Read-only Source proof: internal stores without reactive consumers.

This does not change generated code, waive method semantics, or prove arbitrary
external observers. Missing or inconclusive analysis grants no exemption.
"""
import json
import subprocess
from functools import lru_cache
from pathlib import Path


@lru_cache(maxsize=96)
def source_internal_store_observation(code, vue=''):
    if not vue:
        return {'proofs': []}
    try:
        result = subprocess.run(
            ['node', str(Path(__file__).with_suffix('.cjs'))],
            input=json.dumps({'source': vue, 'code': code}),
            text=True, encoding='utf-8', capture_output=True, check=True, timeout=15,
        )
        data = json.loads(result.stdout)
        if not isinstance(data, dict) or not isinstance(data.get('proofs'), list):
            return {'proofs': [], 'error': 'invalid_internal_store_analysis'}
        return data
    except (OSError, subprocess.SubprocessError, TypeError, ValueError) as exc:
        return {'proofs': [], 'error': type(exc).__name__}
