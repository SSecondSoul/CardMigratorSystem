"""Explicit operator skip, then freeze only the three never-submitted sources.

No graph execution, model call, old batch rewrite, or cross-version admission.
An uncertain database write is never retried by this script.
"""
import json
import time

import run_experiment as runner
from analyze_coverage import read, hashed, write_once
from verify_execution_db_recovery_v3 import DEST, BATCH, KEY, source_binding
from verify_heartbeat_recovery_v1 import seal
from run_worker_diagnostic import diagnostic

NAME = 'real_system_experiment70_v6_remaining3_db3_20261201'
SAMPLES = ['trip_itinerary_planner', 'warehouse_picking_wave', 'workflow_diagram_editor']
REASON = 'operator_skipped_infrastructure_interruption'
OUTPUT = DEST / 'operator_skip_remaining3'


def verify_proofs():
    proof = read(DEST / 'regression/test-results.json')
    if not proof['successful'] or proof['implementation_sha256'] != source_binding():
        raise ValueError('verified_current_implementation_required')
    for name in ('before', 'user_diagnostic', 'red', 'regression', 'cloud', 'review', 'continuation_audit'):
        root = DEST / name
        for line in (root / 'SHA256SUMS.txt').read_text(encoding='utf-8').splitlines():
            fingerprint, relative = line.split('  ', 1)
            if hashed(runner.inside(root / relative, root)) != fingerprint:
                raise ValueError('sealed_evidence_changed')
    for relative, fingerprint in read(DEST / 'before/batch_files_sha256.json').items():
        if hashed(BATCH / relative) != fingerprint:
            raise ValueError('old_batch_changed')


def snapshot(connection):
    from sqlalchemy import select
    from card_migration_system.persistence.migrations import jobs, calls, files
    from card_migration_system.reporting.identity import digest
    row = dict(connection.execute(select(jobs).where(jobs.c.id == KEY)).mappings().one())
    call_rows = [dict(x) for x in connection.execute(select(calls).where(
        calls.c.job_id == KEY).order_by(calls.c.ordinal)).mappings()]
    file_rows = [dict(x) for x in connection.execute(select(files).where(
        files.c.job_id == KEY).order_by(files.c.relative_path)).mappings()]
    unchanged = {k: v for k, v in row.items() if k not in ('status', 'stop_reason', 'updated_at')}
    return {'migration_id': KEY, 'status': row['status'], 'stage': row['stage'],
        'stop_reason': row['stop_reason'], 'updated_at': row['updated_at'],
        'request_sha256': row['request_sha256'], 'binding_sha256': digest(row['binding']),
        'unchanged_job_fields_sha256': digest(unchanged), 'calls_sha256': digest(call_rows),
        'files_sha256': digest(file_rows), 'file_count': len(file_rows),
        'calls': [{'ordinal': x['ordinal'], 'status': x['status'],
                   'request_sha256': x['request_sha256']} for x in call_rows]}


def main():
    from sqlalchemy import select, update
    from card_migration_system.persistence.migrations import jobs
    from card_migration_system.persistence.worker_health import workers
    from card_migration_system.persistence.database import transaction
    from card_migration_system.persistence.runtime_lock import execution_guard
    verify_proofs()
    if OUTPUT.exists() or runner.batch_dir(NAME).exists():
        raise ValueError('operator_action_exists_read_and_reconcile_do_not_repeat')
    parent = read(BATCH / 'checkpoint.json')
    samples = read(BATCH / 'samples.json')
    pending = [s for s in samples if s['id'] not in parent['jobs']]
    if [s['id'] for s in pending] != SAMPLES or len(parent['results']) != 4:
        raise ValueError('expected_four_collected_one_interrupted_three_unsubmitted')
    load, Service, _, binding, _, digest = runner.imports()
    settings = load(config_file=read(BATCH / 'protocol.json')['system_config'])
    base = Service(settings)
    try:
        # A worker cannot claim this job while the status transition is made.
        with execution_guard(settings.runtime_dir):
            with base.engine.connect() as connection:
                if connection.scalar(select(workers.c.id).where(
                        workers.c.state == 'migration_worker',
                        workers.c.last_seen > time.time() - 35).limit(1)):
                    raise ValueError('stop_worker_before_operator_skip')
                before = snapshot(connection)
                active = connection.execute(select(jobs.c.id).where(
                    jobs.c.status.in_(['queued', 'running']))).scalars().all()
                if active != [KEY]:
                    raise ValueError('unexpected_other_active_jobs')
                existing = connection.scalar(select(jobs.c.id).where(jobs.c.idempotency_key.in_(
                    [NAME + '_' + runner.sha256(s.encode()).hexdigest()[:16] for s in SAMPLES])).limit(1))
                if existing:
                    raise ValueError('remaining_source_job_already_exists')
            audit = read(DEST / 'continuation_audit/audit.json')
            if (before['status'] != 'running' or before['binding_sha256'] != audit['old_binding_digest']
                    or before['request_sha256'] != audit['request_sha256']
                    or before['file_count'] != 30
                    or any(c['status'] != 'returned' for c in before['calls'])
                    or len(before['calls']) != 3):
                raise ValueError('interrupted_job_changed_requires_review')
            intent = {'recorded_at': runner.now(), 'action': 'operator_skip_not_quality_failure',
                'migration_id': KEY, 'sample_id': 'topology_editor', 'before': before,
                'target_status': 'review_required', 'stop_reason': REASON,
                'model_calls_authorized_for_skipped_job': 0, 'cross_version_admission': False,
                'old_batch_protocol_and_results_rewritten': False,
                'decision': 'user_requested_skip_current_task_and_continue_next',
                'new_batch': NAME, 'remaining_sample_ids': SAMPLES}
            write_once(OUTPUT / 'intent.json', intent)
            try:
                with transaction(base.engine) as session:
                    result = session.execute(update(jobs).where(jobs.c.id == KEY,
                        jobs.c.status == before['status'], jobs.c.updated_at == before['updated_at'],
                        jobs.c.request_sha256 == before['request_sha256']).values(
                            status='review_required', stop_reason=REASON, updated_at=time.time()))
                    if result.rowcount != 1:
                        raise ValueError('conditional_skip_not_applied')
            except Exception as error:
                write_once(OUTPUT / 'uncertain_write.json', {'status': 'reconcile_read_only_no_retry',
                    'diagnostic': diagnostic(error), 'model_calls': 0})
                raise
            with base.engine.connect() as connection:
                after = snapshot(connection)
            retained = ('unchanged_job_fields_sha256', 'calls_sha256', 'files_sha256')
            if (after['status'] != 'review_required' or after['stop_reason'] != REASON
                    or any(before[k] != after[k] for k in retained)):
                raise ValueError('skip_readback_requires_review')
            write_once(OUTPUT / 'completion.json', {'status': 'operator_skipped_preserved_for_review',
                'recorded_at': runner.now(), 'after': after, 'retained_fields_verified': list(retained),
                'model_calls': 0, 'automatic_quality_result_created': False})
        folder = runner.batch_dir(NAME)
        runner.prepare(folder, sample_ids=SAMPLES)
        old, new = read(BATCH / 'protocol.json'), read(folder / 'protocol.json')
        invariants = read(BATCH / 'continuation.json')['unchanged_migration_configuration']
        if any(old[k] != new[k] for k in invariants):
            raise ValueError('migration_configuration_changed')
        identity = lambda rows: [(s['id'], s['vue_sha256'], s['complexity'], s['component_name']) for s in rows]
        if identity(pending) != identity(read(folder / 'samples.json')):
            raise ValueError('remaining_source_identity_changed')
        current = digest(binding(settings))
        if current != new['binding_digest'] or current != audit['current_binding_digest']:
            raise ValueError('current_binding_changed')
        matching = runner.worker_available(base, current)
        continuation = {'status': 'prepared', 'parent_batch': BATCH.name,
            'supplement_batch': NAME, 'sample_ids': SAMPLES, 'configured': 3,
            'original_v6_collected': 62, 'original_v6_passed': 47,
            'hb2_collected': 4, 'hb2_passed': 3,
            'operator_skipped': {'sample_id': 'topology_editor', 'migration_id': KEY,
                'quality_verdict': 'not_concluded', 'reason': REASON},
            'automatic_results_collected': 66, 'automatic_passed': 50,
            'same_implementation_for_all70': False, 'keep_version_counts_separate': True,
            'unchanged_migration_configuration': invariants, 'binding_digest': current,
            'matching_worker_online': matching, 'real_model_calls_during_preparation': 0,
            'old_jobs_recreated': False, 'old_batch_modified': False,
            'unknown_localization_workspace_call_preserved': True,
            'skip_receipt': str((OUTPUT / 'completion.json').relative_to(runner.ROOT))}
        write_once(folder / 'continuation.json', continuation)
        write_once(OUTPUT / 'continuation.json', continuation)
        verify_proofs()
        seal(OUTPUT)
        print(json.dumps({'status': 'prepared_waiting_for_matching_worker' if not matching else 'prepared_worker_matches',
            'skipped_sample': 'topology_editor', 'remaining': 3, 'batch': NAME,
            'matching_worker_online': matching, 'model_calls': 0,
            'expected_worker_binding_sha256': current}), flush=True)
    finally:
        base.engine.dispose()


if __name__ == '__main__':
    try:
        main()
    except Exception as error:
        print(json.dumps({'status': 'blocked', 'diagnostic': diagnostic(error),
            'automatic_retry': False}), flush=True)
        raise SystemExit(1)
