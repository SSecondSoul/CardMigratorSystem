"""Freeze/replay the complete v6 coverage; no DB, keys, or paid model calls."""
import argparse
import base64
from collections import Counter
from concurrent.futures import ThreadPoolExecutor, as_completed
import json
from pathlib import Path

import run_experiment as runner
from analyze_coverage import read, hashed, write_once
from replay_general_repairs_v3 import binding

BATCHES = ['real_system_experiment70_v6_20261130',
    'real_system_experiment70_v6_remaining8_hb2_20261201',
    'real_system_experiment70_v6_remaining3_db3_20261201']
DEST = runner.RUNS / 'generation_repairs_v7_20261201'


def inventory():
    rows, fingerprints = [], {}
    for batch in BATCHES:
        root = runner.batch_dir(batch)
        checkpoint = read(root / 'checkpoint.json')
        for name in ('checkpoint.json', 'summary.json', 'samples.json', 'protocol.json', 'implementation_sha256.json'):
            fingerprints[(root / name).relative_to(runner.ROOT).as_posix()] = hashed(root / name)
        for sample in read(root / 'samples.json'):
            result = checkpoint['results'].get(sample['id'])
            if not result:
                continue
            folder = root / 'samples' / sample['slug']
            for line in (folder / 'SHA256SUMS.txt').read_text(encoding='utf-8').splitlines():
                fingerprint, relative = line.split('  ', 1)
                path = runner.inside(folder / relative, folder)
                if hashed(path) != fingerprint:
                    raise ValueError('historical_export_changed')
            for path in folder.rglob('*'):
                if path.is_file():
                    fingerprints[path.relative_to(runner.ROOT).as_posix()] = hashed(path)
            source = root / sample['frozen_vue']
            if hashed(source) != sample['vue_sha256']:
                raise ValueError('historical_source_changed')
            fingerprints[source.relative_to(runner.ROOT).as_posix()] = hashed(source)
            report = read(folder / 'report.json')
            assessment = report.get('assessment') or {}
            revisions = [read(p) for p in (folder / 'artifacts/revisions').glob('*.json')]
            accepted = next((r for r in revisions if r['file']['sha256'] == assessment.get('revision_sha256')), None)
            rows.append({'sample': sample, 'batch': batch, 'result': result,
                'folder': folder.relative_to(runner.ROOT).as_posix(),
                'assessment': assessment, 'accepted_revision': accepted['number'] if accepted else None,
                'decisions': report.get('state', {}).get('decisions', []),
                'failure_records': [read(p) for p in (folder / 'artifacts').glob('failure-*.json')]})
    if len(rows) != 69 or len({r['sample']['id'] for r in rows}) != 69:
        raise ValueError('expected_69_unique_collected_and_one_operator_skip')
    return rows, fingerprints


def freeze():
    if DEST.exists():
        raise ValueError('immutable_version_already_exists')
    rows, fingerprints = inventory()
    implementation = binding()
    write_once(DEST / 'before/corpus.json', rows)
    write_once(DEST / 'before/input_sha256.json', fingerprints)
    write_once(DEST / 'before/implementation_sha256.json', implementation)
    for name in implementation:
        runner.write_once(DEST / 'before/implementation' / name, (runner.SYSTEM / name).read_bytes())
    codes = Counter(c for r in rows if not r['result']['passed'] and not r['result']['unknown_calls']
        for c in r['result']['error_codes'])
    write_once(DEST / 'before/summary.json', {'collected': len(rows),
        'passed': sum(r['result']['passed'] for r in rows),
        'known_nonpassed': sum(not r['result']['passed'] and not r['result']['unknown_calls'] for r in rows),
        'unknown_response': sum(bool(r['result']['unknown_calls']) for r in rows),
        'operator_skipped': ['topology_editor'], 'codes_by_known_nonpassed': dict(codes),
        'historical_results_immutable': True, 'model_calls': 0,
        'not_a_single_version_or_independent_test_rate': True})
    print(json.dumps({'status': 'frozen', 'collected': len(rows), 'files': len(fingerprints), 'model_calls': 0}), flush=True)


def inspect(row, phase, browser_checks, candidate_gate=False):
    from card_migration_system.config import load_settings
    from card_migration_system.runtime import profile
    from card_migration_system.adapters.browser import BrowserEvaluator
    from card_migration_system.adapters.legacy_checks import legacy_stage
    from card_migration_system.adapters.syntax import target_syntax
    from card_migration_system.stages.normalization import normalize_proposal
    from replay_general_repairs_v3 import evaluate
    dest = DEST / phase / row['sample']['id']
    settings = load_settings(project_root=runner.SYSTEM, environ={})
    runtime = profile(settings)
    folder = runner.ROOT / row['folder']
    source = (runner.batch_dir(row['batch']) / row['sample']['frozen_vue']).read_bytes().decode('utf-8')
    artifact = folder / 'artifacts'
    code = (artifact / 'revisions' / f"{row['accepted_revision']}.san").read_bytes().decode('utf-8')
    ssm = read(artifact / 'ssm.json')['ssm']
    browser = BrowserEvaluator(settings, runtime)
    result = {'sample_id': row['sample']['id'], 'historical_passed': row['result']['passed'],
        'scope': 'offline_frozen_artifact_not_new_model_generation', 'model_calls': 0}
    normalized = normalize_proposal(settings, legacy_stage, browser, source, code, ssm, row['assessment'])
    result['normalization'] = {k: v for k, v in normalized.items() if k != 'code'}
    candidate = normalized['code']
    runner.write_once(dest / 'candidate.san', candidate.encode())
    result['changed'] = candidate != code
    result['syntax'] = target_syntax(settings, source, candidate)
    if result['syntax']['status'] == 'pass':
        checked = legacy_stage(settings.repository_root, 'validate', source=source, code=candidate, ssm=ssm)
        write_once(dest / 'static.json', checked)
        result['static_passed'] = checked['validation_passed']
        result['codes'] = sorted({x['code'] for x in checked['validation_errors']})
        if browser_checks:
            request = read(artifact / 'request.json')['request']
            spec = {k: request[k] for k in ('props', 'actions', 'thresholds')}
            observed, raw = evaluate(settings, runtime, source, candidate, ssm, spec, checked)
            result['assessment'] = observed
            if raw:
                for side in ('vue', 'san'):
                    if raw.get(side, {}).get('png'):
                        runner.write_once(dest / (side + '.png'), base64.b64decode(raw[side].pop('png')))
                write_once(dest / 'browser.json', raw)
            if candidate_gate:
                from card_migration_system.stages.evaluation import candidate_decision
                if candidate == code:
                    # No proposal is submitted to a production candidate gate.
                    # Its freshly retested parent remains the accepted artifact.
                    result['candidate_gate']={'accepted':False,'reason':'unchanged_parent_retained',
                        'accepted_artifact_passed':observed.get('passed') is True}
                else:
                    before, previous_raw=evaluate(settings,runtime,source,code,ssm,spec)
                    write_once(dest / 'parent-assessment.json',before)
                    if previous_raw:
                        for side in ('vue','san'):
                            if previous_raw.get(side,{}).get('png'):
                                runner.write_once(dest / ('parent-'+side+'.png'),base64.b64decode(previous_raw[side].pop('png')))
                        write_once(dest / 'parent-browser.json',previous_raw)
                    decision=candidate_decision(before,observed) if 'dimensions' in before and 'dimensions' in observed else {
                        'accepted':False,'reason':'offline_assessment_blocked'}
                    result['candidate_gate']={**decision,'accepted_artifact_passed':
                        (observed if decision['accepted'] else before).get('passed') is True}
    write_once(dest / 'result.json', result)
    return result


def replay(phase, all_rows, browser_checks, sample_ids=None, candidate_gate=False):
    from card_migration_system.adapters.engine import verify_engine
    from card_migration_system.config import load_settings
    rows, hashes = inventory()
    if hashes != read(DEST / 'before/input_sha256.json'):
        raise ValueError('frozen_corpus_changed')
    selected = [r for r in rows if not r['result']['unknown_calls'] and r['accepted_revision'] is not None
        and (all_rows or not r['result']['passed']) and (not sample_ids or r['sample']['id'] in sample_ids)]
    if sample_ids and {r['sample']['id'] for r in selected} != set(sample_ids):
        raise ValueError('unavailable_or_excluded_sample_requested')
    output = DEST / phase
    if output.exists():
        raise ValueError('immutable_phase_already_exists')
    implementation = binding()
    runner_sha256=hashed(Path(__file__))
    verify_engine(load_settings(project_root=runner.SYSTEM, environ={}).repository_root)
    write_once(output / 'protocol.json', {'implementation_sha256': implementation,
        'samples': [r['sample']['id'] for r in selected], 'browser_checks': browser_checks,
        'candidate_gate':candidate_gate,'runner_sha256':runner_sha256,'model_calls': 0})
    results = []
    with ThreadPoolExecutor(max_workers=2) as pool:
        for future in as_completed({pool.submit(inspect, r, phase, browser_checks,candidate_gate): r for r in selected}):
            result = future.result()
            results.append(result)
            print(json.dumps({'completed': len(results), 'total': len(selected), 'sample': result['sample_id'],
                'syntax': result['syntax']['status'], 'static': result.get('static_passed'),
                'codes': result.get('codes'), 'changed': result['changed'],
                'passed': result.get('assessment', {}).get('passed')}, ensure_ascii=True), flush=True)
    if binding() != implementation or inventory()[1] != hashes or hashed(Path(__file__))!=runner_sha256:
        raise ValueError('implementation_or_historical_input_changed_during_replay')
    write_once(output / 'results.json', sorted(results, key=lambda r: r['sample_id']))
    write_once(output / 'summary.json', {'records': len(results), 'model_calls': 0,
        'syntax_passed': sum(r['syntax']['status'] == 'pass' for r in results),
        'static_passed': sum(bool(r.get('static_passed')) for r in results),
        'configured_checks_passed': sum(r.get('assessment', {}).get('passed') is True for r in results),
        'candidate_gate_executed':candidate_gate,
        'accepted_artifacts_passed':sum(r.get('candidate_gate',{}).get('accepted_artifact_passed') is True for r in results) if candidate_gate else None,
        'historically_passed_records':sum(r['historical_passed'] for r in results),
        'historical_passes_still_passing':sum(r['historical_passed'] and r.get('assessment',{}).get('passed') is True for r in results),
        'historical_evidence_unchanged': True, 'offline_replay_not_new_generation': True})


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('phase')
    parser.add_argument('--all', action='store_true')
    parser.add_argument('--browser', action='store_true')
    parser.add_argument('--samples', nargs='+')
    parser.add_argument('--candidate-gate',action='store_true')
    args = parser.parse_args()
    if args.phase == 'freeze': freeze()
    else:
        if args.candidate_gate and not args.browser:raise ValueError('candidate_gate_requires_full_browser_evaluation')
        replay(args.phase, args.all, args.browser, args.samples,args.candidate_gate)
