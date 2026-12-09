"""Fresh proof for the standalone native identity-owner implementation.

This is not a generic diagnostic waiver. Every claimed watcher/factory/method
is rebound to the exact source and complete regenerated San artifact.
"""
from functools import lru_cache
from hashlib import sha256
import json
from pathlib import Path
import re
import subprocess


def source_owned_component_semantics(code, vue=''):
    if not re.search(r'this\.__sourceOwners_[0-9a-f]{14}', code):
        return {'eligible': False, 'present': False, 'watch_contracts': [],
                'transaction_contracts': [], 'initialization_contracts': []}
    if not vue:
        return {'eligible': False, 'present': True, 'reason': 'owned_source_missing',
                'watch_contracts': [], 'transaction_contracts': [], 'initialization_contracts': []}
    return _run(code, vue)


@lru_cache(maxsize=32)
def _run(code, vue):
    fallback = {'eligible': False, 'present': True, 'watch_contracts': [],
                'transaction_contracts': [], 'initialization_contracts': []}
    try:
        helper = Path(__file__).parent / 'owners/validation.cjs'
        proc = subprocess.run(['node', str(helper)],
            input=json.dumps({'code': code, 'source': vue}).encode('utf8'),
            capture_output=True, check=True, timeout=45)
        if len(proc.stdout) > 4 * 1024 * 1024:
            raise ValueError('owned_contract_output_limit')
        result = json.loads(proc.stdout)
        if result.get('runtime_verified') is True and (result.get('source_sha256') != sha256(vue.encode('utf8')).hexdigest()
                or result.get('artifact_sha256') != sha256(code.encode('utf8')).hexdigest()):
            raise ValueError('owned_contract_input_hash_mismatch')
        if result.get('eligible') is not True:
            return {**fallback, **result, 'reason': result.get('reason', 'owned_contract_unproven')}
        return {**result, 'present': True}
    except (OSError, ValueError, TypeError, subprocess.SubprocessError) as error:
        return {**fallback, 'reason': type(error).__name__}


def discharges_finding(proof, finding):
    """Match only a new proved contract's exact legacy obligation location."""
    if proof.get('eligible') is not True:
        return False
    code, location = finding.get('code'), finding.get('location', '')
    for watcher in proof.get('watch_contracts', []):
        if watcher.get('owner') != 'parent':
            continue
        identity = 'script.parent.watch@' + ','.join(watcher['fields'])
        if ((code == 'source_parent_watch_not_landed' and location == identity)
                or (code == 'source_parent_watch_exception_policy_unproven'
                    and location == identity + '/exception-policy')):
            return True
    for initializer in proof.get('initialization_contracts', []):
        if initializer.get('factory_landed') is not True or location != initializer.get('contract'):
            continue
        if code == 'source_child_factory_not_landed':
            return True
        if code == 'source_child_watch_not_landed':
            owner = 'parent.components.' + initializer['registered_tag']
            if any(w.get('owner') == owner and initializer['prop'] in w.get('fields', [])
                   for w in proof.get('watch_contracts', [])):
                return True
    if code == 'source_array_transaction_not_landed':
        match = re.fullmatch(r'script\.methods\.([\w$]+)@([\w$]+)', location)
        if match:
            return any(row.get('owner') == 'parent' and row.get('name') == match[1]
                       and match[2] in row.get('owned_fields', [])
                       for row in proof.get('transaction_contracts', []))
    return False
