"""Compare two complete frozen real70 batches, offline and without reruns.

Reuses the existing receipt/export verifier. Output is a new immutable folder;
running batches, changed sources, missing receipts and changed exports fail shut.
"""
import argparse
import ast
from collections import Counter
import json
from pathlib import Path
import re

import analyze_coverage as coverage
import analyze_real_v4 as previous

RUNS = coverage.RUNS
COMPARABLE = (
    'strategy', 'max_repair_rounds', 'props', 'actions', 'thresholds',
    'runtime_profile', 'max_calls_per_sample', 'max_calls_whole_batch',
    'dataset_evidence_class', 'excluded_example_groups', 'model_temperature',
    'input_manifest_sha256', 'reference_san_used_as_input',
)


def name(value):
    if not re.fullmatch(r'[A-Za-z0-9_-]{1,100}', value):
        raise ValueError('expected_single_directory_name')
    return value


def ready(root, batches):
    for batch in batches:
        checkpoint = coverage.read(root / batch / 'checkpoint.json')
        if checkpoint['status'] != 'completed' or len(checkpoint['results']) != 70:
            return {'status': 'not_ready', 'batch': batch,
                    'batch_status': checkpoint['status'],
                    'completed': len(checkpoint['results']), 'analysis_written': False}
    return None


def summarize(rows, protocols, baseline, batch):
    old = [r for r in rows if r['batch'] == baseline]
    new = [r for r in rows if r['batch'] == batch]
    if len(old) != 70 or len(new) != 70:
        raise ValueError('two_complete_seventy_batches_required')
    pairs = previous.compare_rows(old, new)
    comparison = {k: {'same': protocols[baseline].get(k) == protocols[batch].get(k),
                      'old': protocols[baseline].get(k), 'new': protocols[batch].get(k)}
                  for k in COMPARABLE}
    transitions = Counter(r['transition'] for r in pairs)
    result = {
        'scope': 'real_model_development_rerun_same_sources_not_independent_holdout',
        'baseline': baseline, 'batch': batch, 'configured_per_batch': 70,
        'old_passed': sum(r['passed'] for r in old),
        'new_passed': sum(r['passed'] for r in new),
        'old_pass_rate': sum(r['passed'] for r in old) / 70,
        'new_pass_rate': sum(r['passed'] for r in new) / 70,
        'net_pass_change': sum(r['passed'] for r in new) - sum(r['passed'] for r in old),
        'transitions': {k: transitions[k] for k in
                        ('kept_pass', 'gained_pass', 'lost_pass', 'still_not_passed')},
        'by_complexity': {k: {
            'configured': sum(r['complexity'] == k for r in pairs),
            'old_passed': sum(r['old_passed'] for r in pairs if r['complexity'] == k),
            'new_passed': sum(r['new_passed'] for r in pairs if r['complexity'] == k),
        } for k in ('simple', 'medium', 'complex')},
        'usage_by_batch': previous.usage_by_batch(rows),
        'new_stop_reasons': dict(Counter(r['stop_reason'] for r in new)),
        'new_final_code_sample_counts': dict(Counter(
            c for r in new if not r['passed'] for c in set(r['final_diagnostic_codes']))),
        'protocol_comparison': comparison,
        'controlled_configuration_equal': all(v['same'] for v in comparison.values()),
        'different_versions_not_pooled': True,
        'old_results_not_reclassified': True,
        'interaction_and_manual': 'not_run_not_pass',
        'no_model_or_db_calls_from_analysis': True,
        'remaining_failure_count': sum(not r['passed'] for r in new),
    }
    return result, pairs, new


def notebook(output):
    first = ("import json\nfrom pathlib import Path\nname=" + repr(output.name) +
             "\nbase=next(p for root in [Path.cwd(),*Path.cwd().parents] "
             "for p in [root,root/'experiment_runs'/name] "
             "if p.name==name and (p/'summary.json').is_file())\n"
             "summary=json.loads((base/'summary.json').read_text(encoding='utf-8'))\nsummary")
    cells, scope = [], {}
    for index, source in enumerate((first,
            "pairs=json.loads((base/'pairs.json').read_text(encoding='utf-8'))\n"
            "[(r['component'],r['transition'],r['new_diagnostic_codes']) "
            "for r in pairs if not r['new_passed']]",
            "ledger=json.loads((base/'diagnostic_ledger.json').read_text(encoding='utf-8'))\nledger"), 1):
        tree = ast.parse(source)
        exec(compile(ast.Module(body=tree.body[:-1], type_ignores=[]), '<analysis-cell>', 'exec'), scope)
        value = eval(compile(ast.Expression(tree.body[-1].value), '<analysis-cell>', 'eval'), scope)
        cells.append({'id': 'real-batch-analysis-' + str(index), 'cell_type': 'code',
                      'metadata': {}, 'execution_count': index, 'source': source,
                      'outputs': [{'output_type': 'execute_result', 'execution_count': index,
                                   'metadata': {}, 'data': {'text/plain': repr(value)}}]})
    return {'nbformat': 4, 'nbformat_minor': 5,
            'metadata': {'execution': {'runner': 'local_python_ast_cells', 'executed_cells': len(cells)}},
            'cells': cells}


def analyze(root, baseline, batch, output_name):
    baseline, batch, output_name = map(name, (baseline, batch, output_name))
    if baseline == batch:
        raise ValueError('comparison_requires_different_batches')
    output = coverage.inside(root / output_name, root)
    if output.exists():
        raise ValueError('choose_new_immutable_analysis_directory')
    pending = ready(root, (baseline, batch))
    if pending:
        return pending
    rows, details, snapshots, stats, protocols = coverage.collect(root=root, batches=(baseline, batch))
    # collect validates every sample export, model receipt and frozen implementation.
    for batch_name in (baseline, batch):
        folder = root / batch_name
        if protocols[batch_name].get('runner_sha256'):
            path = folder / 'runner.py'
            if coverage.hashed(path) != protocols[batch_name]['runner_sha256']:
                raise ValueError('frozen_batch_runner_hash_mismatch')
            snapshots[path.relative_to(root).as_posix()] = coverage.hashed(path)
    summary, pairs, new = summarize(rows, protocols, baseline, batch)
    # Existing incident helpers bind to their original RUNS. Never silently use
    # another tree when a temporary/custom analysis root is supplied.
    if root.resolve() != previous.RUNS.resolve():
        raise ValueError('incident_verification_requires_repository_runs_root')
    summary['operational_incidents'] = previous.incidents_for(root / batch, new)
    summary['operational_resume_decisions'] = previous.decisions_for(root / batch, new)
    for record in summary['operational_incidents'] + summary['operational_resume_decisions']:
        snapshots[record['file']] = record['sha256']
    summary['batches'] = stats
    summary['analysis_sources_sha256'] = {p.name: coverage.hashed(p) for p in (
        Path(__file__), Path(coverage.__file__), Path(previous.__file__))}
    ledger = []
    for code in sorted({c for r in new if not r['passed'] for c in r['final_diagnostic_codes']}):
        affected = [r for r in new if not r['passed'] and code in r['final_diagnostic_codes']]
        ledger.append({'code': code, 'family': coverage.diagnostic_family(code),
                       'affected_samples': len(affected),
                       'interpretation': 'overlapping_detector_findings_not_manual_defect_count',
                       'evidence': [{k: r[k] for k in ('sample_id', 'migration_id', 'report')} for r in affected]})
    for relative, digest in snapshots.items():
        if coverage.hashed(root / relative) != digest:
            raise ValueError('evidence_changed_during_analysis')
    for relative, value in (
        ('summary.json', summary), ('pairs.json', pairs), ('sample_records.json', rows),
        ('remaining_failures.json', [r for r in new if not r['passed']]),
        ('diagnostic_ledger.json', ledger), ('input_sha256.json', snapshots),
    ):
        coverage.write_once(output / relative, value)
    coverage.write_once(output / 'analysis.ipynb', notebook(output))
    coverage.write_once(output / 'SHA256SUMS.txt', ''.join(
        coverage.hashed(p) + '  ' + p.relative_to(output).as_posix() + '\n'
        for p in sorted(output.rglob('*')) if p.is_file()))
    return {'status': 'analyzed', 'output': output_name, 'old_passed': summary['old_passed'],
            'new_passed': summary['new_passed'], 'transitions': summary['transitions'],
            'controlled_configuration_equal': summary['controlled_configuration_equal']}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--baseline', required=True)
    parser.add_argument('--batch', required=True)
    parser.add_argument('--output', required=True)
    args = parser.parse_args()
    result = analyze(RUNS, args.baseline, args.batch, args.output)
    print(json.dumps(result, ensure_ascii=True))
    return 0 if result['status'] == 'analyzed' else 2


if __name__ == '__main__':
    raise SystemExit(main())
