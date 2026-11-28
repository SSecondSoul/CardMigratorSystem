"""Audit the requested v17 repair/next70 iteration, not universal correctness.

Offline only. UTF-8 file execution avoids PowerShell stdin text substitution.
Historical analysis and the original continuation record are never rewritten.
"""
import ast
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import re

import analyze_coverage as a
import analyze_real_v4 as comparison


def main():
    root = a.ROOT
    batch = a.RUNS / 'real_system_experiment70_v5_20261128'
    analysis = a.RUNS / 'analysis_real_v5_vs_v4_20261128'
    summary = a.read(analysis / 'summary.json')
    checkpoint = a.read(batch / 'checkpoint.json')
    local = a.read(batch / 'summary.json')
    samples = a.read(batch / 'samples.json')
    assert checkpoint['status'] == local['run_status'] == 'completed'
    assert len(checkpoint['results']) == len(checkpoint['jobs']) == len(samples) == 70
    assert local['pending'] == 0 and local['active_migration_id'] is None
    assert summary['new_passed'] == local['passed'] == 49 and summary['net_pass_change'] == 1
    assert summary['transitions'] == {'kept_pass': 46, 'gained_pass': 3,
                                      'lost_pass': 2, 'still_not_passed': 19}
    assert summary['controlled_configuration_equal']
    verified_files = 0
    for line in (analysis / 'SHA256SUMS.txt').read_text(encoding='utf-8').splitlines():
        digest, relative = line.split('  ', 1)
        assert a.hashed(a.inside(analysis / relative, analysis)) == digest
        verified_files += 1
    inputs = a.read(analysis / 'input_sha256.json')
    for relative, digest in inputs.items():
        assert a.hashed(a.inside(a.RUNS / relative, a.RUNS)) == digest

    ids, receipts, unknown, prompts, usage = [], 0, 0, 0, 0
    for sample in samples:
        folder = batch / 'samples' / sample['slug']
        report = a.read(folder / 'report.json')
        record = checkpoint['results'][sample['id']]
        ids.append(report['migration_id'])
        assert report['migration_id'] == checkpoint['jobs'][sample['id']]['migration_id']
        assert report['status'] == record['status'] and report['stop_reason'] == record['stop_reason']
        assert 1 <= report['model_calls_started'] <= 4
        assert record['passed'] == (report['status'] == 'finished' and report['assessment']['passed'] is True)
        gen = folder / 'artifacts/calls/0'
        request, receipt = a.read(gen / 'request.json'), a.read(gen / 'receipt.json')
        assert receipt['provenance'] == 'qwen' and receipt['valid'] and receipt['http_status'] == 200
        assert receipt['request_sha256'] == request['sha256']
        ssm, selection = a.read(folder / 'artifacts/ssm.json'), a.read(folder / 'artifacts/prompt-selection.json')
        assert selection['strategy'] == 'ssm' and selection['generation_context']['all_ssm_values_preserved']
        message = request['messages'][-1]['content']
        assert json.loads(message.split('--- SSM ---\n', 1)[1]) == ssm['ssm']
        assert sha256(message.encode()).hexdigest() == selection['generation_context']['after_message_sha256']
        assert a.read(folder / 'artifacts/revisions/0.json')['origin'] == 'generation'
        prompts += 1
        for call in report['calls']:
            callroot = folder / 'artifacts/calls' / str(call['ordinal'])
            if call['status'] == 'unknown':
                assert not (callroot / 'receipt.json').exists() and not (callroot / 'response.json').exists()
                unknown += 1
            else:
                got, sent = a.read(callroot / 'receipt.json'), a.read(callroot / 'request.json')
                assert call['status'] == 'returned' and got['provenance'] == 'qwen'
                assert got['request_sha256'] == sent['sha256']
                receipts += 1
                usage += (got['usage'] or {}).get('total_tokens', 0)
    assert len(set(ids)) == 70 and prompts == 70
    assert (receipts, unknown, usage) == (123, 1, 2951847)
    assert local['model_calls'] == receipts + unknown == 124
    assert local['known_total_tokens'] == usage
    rows = a.read(analysis / 'sample_records.json')
    old_rows = [r for r in rows if r['batch'] == summary['baseline']]
    assert set(ids).isdisjoint({r['migration_id'] for r in old_rows})
    remaining = a.read(analysis / 'remaining_failures.json')
    assert len(remaining) == 21 and Counter(r['stop_reason'] for r in remaining) == {
        'repair_budget_exhausted': 20, 'model_response_unknown_no_automatic_retry': 1}
    assert all(r['dimensions'].get('interaction') == 'not_run' for r in rows)

    unknown_folder = next(batch / 'samples' / s['slug'] for s in samples if s['id'] == 'MonitoringDashboard')
    decision_path = batch / 'operational_decisions/resume_after_monitoring_dashboard_unknown.json'
    decision = a.read(decision_path)
    assert a.hashed(unknown_folder / 'report.json') == decision['review_report_sha256']
    assert a.hashed(unknown_folder / 'SHA256SUMS.txt') == decision['review_export_manifest_sha256']
    assert not decision['retry_unknown_call'] and not decision['replace_old_result']
    correction_path = batch / 'operational_decisions/resume_confirmation_utf8_addendum.json'
    correction = a.read(correction_path)
    assert correction['user_confirmation'] == '保留待复核，继续剩余 22 项'
    assert correction['original_record_sha256'] == a.hashed(decision_path)
    assert correction['original_record_not_replaced'] and correction['supersedes_confirmation_text_only']
    new_rows = [r for r in rows if r['batch'] == batch.name]
    assert len(comparison.decisions_for(batch, new_rows)) == 2

    notebook, scope = a.read(analysis / 'analysis.ipynb'), {}
    assert notebook['metadata']['execution']['executed_cells'] == 3
    for cell in notebook['cells']:
        tree = ast.parse(cell['source'])
        exec(compile(ast.Module(body=tree.body[:-1], type_ignores=[]), '<audit-notebook>', 'exec'), scope)
        value = eval(compile(ast.Expression(tree.body[-1].value), '<audit-notebook>', 'eval'), scope)
        assert cell['outputs'][0]['data']['text/plain'] == repr(value)
    project = root / 'migration_system'
    implementation = a.read(batch / 'implementation_sha256.json')
    for relative, digest in implementation.items():
        assert a.hashed(batch / relative) == digest
        assert a.hashed(project / Path(relative).relative_to('implementation')) == digest
    proof = a.read(a.RUNS / 'operational_notes/20261128_v17_prerequisites_rechecked_during_v5.json')
    assert proof['tests_passed'] == 375 and proof['same_tested_core_files'] == 212
    assert proof['standalone_outside_checkout_verified'] and proof['original29_and_expanded44_diagnostic_ledger_verified']
    standalone = project / 'var/refactor-verification/20261128_v17_scoped_watch_timer.json'
    assert a.hashed(standalone) == a.read(batch / 'prepare-verification.json')['evidence_sha256']['standalone']
    for relative, digest in a.read(standalone)['implementation_sha256'].items():
        assert a.hashed(project / relative) == digest

    paths = [project / 'docs/REAL_EXPERIMENT_V5_20261128.md', project / 'docs/GENERAL_REPAIRS_V17.md',
             project / 'SYSTEM_GUIDE.md', project / 'DEVELOPMENT_20261116.md', project / 'docs/REUSE_MATRIX.md']
    report = paths[0].read_text(encoding='utf-8')
    for _, relative in re.findall(r'\[([^\]]+)\]\(([^)]+)\)', report):
        assert (paths[0].parent / relative).resolve().exists(), relative
    for expected in ('49', '70.00%', '净增 1 项', '回退 2 项', '2,951,847', '363,438', '20 项修复预算耗尽'):
        assert expected in report, expected
    record = {
        'status': 'requested_generic_repair_and_next70_iteration_verified',
        'objective': '根据这一批完成的70个组件，针对出现的问题，进行通用修复，直至跑下一轮70个组件',
        'next_batch': batch.name, 'next_batch_completed': 70, 'next_batch_passed': 49,
        'next_batch_not_passed_or_review': 21, 'real_model_generation_with_full_ssm_verified_samples': prompts,
        'unique_new_jobs': len(set(ids)), 'returned_qwen_receipts': receipts, 'unknown_calls_not_retried': unknown,
        'known_tokens_not_a_complete_total': usage, 'paired_net_pass_change': 1,
        'paired_transitions': summary['transitions'], 'analysis_payload_files_verified': verified_files,
        'analysis_input_files_verified_unchanged': len(inputs), 'notebook_python_ast_cells_reexecuted': 3,
        'same_version_tests_passed': 375, 'operational_analysis_tests_passed_separately': 16,
        'frozen_implementation_files_verified': len(implementation), 'standalone_verified': True,
        'unknown_report_and_export_manifest_unchanged': True, 'controlled_configuration_equal': True,
        'append_only_utf8_confirmation_addendum_sha256': a.hashed(correction_path),
        'documentation_sha256': {p.relative_to(root).as_posix(): a.hashed(p) for p in paths},
        'analysis_manifest_sha256': a.hashed(analysis / 'SHA256SUMS.txt'),
        'batch_summary_sha256': a.hashed(batch / 'summary.json'), 'audit_script_sha256': a.hashed(Path(__file__)),
        'no_claim_all_migration_failures_fixed': True, 'no_independent_holdout_claim': True,
        'no_unconfigured_interaction_or_manual_pass_claim': True,
        'no_additional_model_or_db_calls_from_audit': True,
    }
    a.write_once(a.RUNS / 'operational_notes/20261128_v17_next70_iteration_completion_audit.json', record)
    print(json.dumps(record, ensure_ascii=True))


if __name__ == '__main__':
    main()
