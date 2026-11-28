"""Immutable intermediate checkpoint; syntax recovery is not migration success."""
from analyze_coverage import RUNS, hashed, read, write_once
from replay_general_repairs_v3 import binding


def main():
    output = RUNS / 'v18_syntax_review_20261128'
    if output.exists():
        raise ValueError('immutable_checkpoint_exists')
    proof = RUNS / 'template_receiver_modifier_v18_20261128'
    replay = RUNS / 'v5_syntax_parents_v18_first_20261128'
    core = binding()
    if read(proof / 'green/result.json')['implementation_sha256'] != core:
        raise ValueError('current_core_differs_from_focused_verification')
    inputs = {}
    for folder in (proof, replay):
        for line in (folder / 'SHA256SUMS.txt').read_text(encoding='utf-8').splitlines():
            digest, relative = line.split('  ', 1)
            if hashed(folder / relative) != digest:
                raise ValueError('evidence_changed')
        inputs[folder.name + '/SHA256SUMS.txt'] = hashed(folder / 'SHA256SUMS.txt')
    write_once(output / 'summary.json', {
        'scope': 'intermediate_generic_syntax_recovery_not_real_batch',
        'implementation_sha256': core, 'focused_tests': 5, 'focused_passed': 5,
        'frozen_parent_replay': read(replay / 'summary.json'),
        'real_v5_passed_unchanged': 49, 'real_model_calls': 0,
        'all_repairs_complete': False, 'next_real_batch_submitted': False})
    write_once(output / 'input_sha256.json', inputs)
    write_once(output / 'SHA256SUMS.txt', ''.join(hashed(p) + '  ' + p.name + '\n'
        for p in sorted(output.iterdir()) if p.is_file()))


if __name__ == '__main__':
    main()
