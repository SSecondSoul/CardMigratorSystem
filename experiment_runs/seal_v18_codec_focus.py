"""Seal production codec/tag/context focused evidence before prompt evolution."""
from analyze_coverage import RUNS, read, write_once, hashed, inside
from replay_general_repairs_v3 import binding


def main():
    output = RUNS / 'v18_codec_focus_20261129'
    if output.exists():
        raise ValueError('immutable_checkpoint_required')
    core, proofs = binding(), {}
    names = ('template_quote_encoding_container_proof_v18_20261128', 'static_template_offsets_v18_20261128',
        'quote_lexical_scope_v18_20261128', 'component_registry_tag_repair_v18_20261128',
        'repair_context_unlocked_v18_20261128')
    for name in names:
        folder = RUNS / name
        for line in (folder / 'SHA256SUMS.txt').read_text(encoding='utf-8').splitlines():
            digest, relative = line.split('  ', 1)
            if hashed(inside(folder / relative, folder)) != digest:
                raise ValueError('focused_payload_changed')
        result = read(folder / 'green/result.json')
        if not result['successful'] or result['implementation_sha256'] != core:
            raise ValueError('same_core_GREEN_required')
        proofs[name] = {'tests': result['tests'], 'manifest_sha256': hashed(folder / 'SHA256SUMS.txt')}
    summary = {'scope': 'production_codec_focused_checkpoint_not_full_regression_or_new_model_rate',
        'implementation_sha256': core, 'focused_passed': sum(r['tests'] for r in proofs.values()),
        'proofs': proofs, 'real_model_calls': 0, 'cloud_database_access': False,
        'shared_san_contract_at_checkpoint': 'san-shared-generation-repair-v8',
        'complete_same_core_regression_still_required': True, 'next_real_batch_submitted': False}
    write_once(output / 'summary.json', summary)
    write_once(output / 'SHA256SUMS.txt', hashed(output / 'summary.json') + '  summary.json\n')
    print('production_codec_focused_checkpoint_sealed')


if __name__ == '__main__':
    main()
