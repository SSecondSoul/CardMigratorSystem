"""Check completed baseline and staged compatibility before local integration."""
from pathlib import Path
import json
from analyze_coverage import ROOT, RUNS, hashed, inside, read, write_once
from replay_general_repairs_v3 import binding


def verify(folder):
    for line in (folder / 'SHA256SUMS.txt').read_text(encoding='utf-8').splitlines():
        digest, relative = line.split('  ', 1)
        if hashed(inside(folder / relative, folder)) != digest:
            raise ValueError('sealed_payload_changed')


def main():
    output = RUNS / 'v18_codec_promotion_gate_20261128'
    if output.exists():
        raise ValueError('immutable_gate_exists')
    core = binding()
    suite = ROOT / 'migration_system/docs/verification/2026-11-28_full_v18_intermediate'
    verify(suite)
    regression = read(suite / 'test-results.json')
    if not regression['successful'] or regression['tests_run'] != 396 or regression['implementation_sha256'] != core:
        raise ValueError('completed_same_core_intermediate_suite_required')
    replay = RUNS / 'v5_parents_v18_intermediate_full_replay_20261128'
    verify(replay)
    result = read(replay / 'summary.json')
    if result['samples'] != 70 or result['historical_pass_now_failed'] or result['effective_passed'] != 51:
        raise ValueError('completed_unchanged_control_baseline_required')
    if read(replay / 'protocol.json')['implementation_sha256'] != core:
        raise ValueError('replay_core_differs')
    stage = RUNS / 'template_codec_v18_staged_lexical_verified_20261128'
    verify(stage)
    staged = read(stage / 'summary.json')
    if not staged['successful'] or staged['tests'] != 13 or staged['shipping_implementation_sha256'] != core:
        raise ValueError('staged_compatibility_required')
    for name, digest in staged['staged_sha256'].items():
        if hashed(RUNS / 'staging_v18_codec/browser' / name) != digest:
            raise ValueError('staged_module_changed_after_compatibility')
    red = {}
    for module, name in {
        'test_template_quote_encoding_v18': 'template_quote_encoding_container_proof_v18_20261128',
        'test_static_template_offsets_v18': 'static_template_offsets_v18_20261128',
        'test_quote_lexical_scope_v18': 'quote_lexical_scope_v18_20261128',
        'test_component_registry_tags_v18': 'component_registry_tag_repair_v18_20261128',
        'test_repair_context_unlocked_v18': 'repair_context_unlocked_v18_20261128',
    }.items():
        folder = RUNS / name
        protocol, observed = read(folder / 'protocol.json'), read(folder / 'red/result.json')
        if protocol['red_implementation_sha256'] != core or observed['errors'] or not observed['failures']:
            raise ValueError('genuine_same_core_RED_required')
        if hashed(ROOT / 'migration_system/tests' / (module + '.py')) != protocol['test_sha256']:
            raise ValueError('test_changed_after_RED')
        red[module] = {'folder': name, 'protocol_sha256': hashed(folder / 'protocol.json'),
            'tests': observed['tests'], 'failures': observed['failures'], 'errors': observed['errors']}
    summary = {'scope': 'local_integration_gate_not_real_batch_authorization_or_success',
        'before_implementation_sha256': core, 'intermediate_tests_passed': 396,
        'intermediate_replay_passed': 51, 'real_v5_passed_unchanged': 49,
        'staged_compatibility_tests_passed': 13, 'staged_sha256': staged['staged_sha256'],
        'RED': red, 'next_real_batch_prepared': False,
        'integration_requires_new_GREEN_full_suite_replay_and_standalone': True,
        'real_model_calls': 0, 'cloud_database_access': False,
        'baseline_suite_manifest_sha256': hashed(suite / 'SHA256SUMS.txt'),
        'baseline_replay_manifest_sha256': hashed(replay / 'SHA256SUMS.txt'),
        'staged_manifest_sha256': hashed(stage / 'SHA256SUMS.txt'), 'script_sha256': hashed(Path(__file__))}
    write_once(output / 'gate.json', summary)
    write_once(output / 'SHA256SUMS.txt', hashed(output / 'gate.json') + '  gate.json\n')
    print(json.dumps({'gate': 'prepared', 'intermediate_tests': 396, 'staged_compatibility_tests': 13,
        'RED_modules': len(red), 'real_model_calls': 0}), flush=True)


if __name__ == '__main__':
    main()
