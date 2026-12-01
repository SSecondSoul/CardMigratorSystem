"""Launch the unchanged Worker with safe error diagnostics, never auto-retry.

Without --execute this only checks initialization and SELECT 1. It does not
register a Worker, submit jobs or call models. No raw exception messages,
SQL parameters, local variables or credentials are printed.
"""
import argparse
from contextlib import contextmanager
import json
from pathlib import Path
import re
import sys
from threading import current_thread, main_thread
import traceback

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'migration_system' / 'src'))


def diagnostic(error):
    frames = []
    for frame in traceback.extract_tb(error.__traceback__):
        path = Path(frame.filename).resolve()
        if path.is_relative_to(ROOT):
            frames.append({'file': path.relative_to(ROOT).as_posix(),
                           'line': frame.lineno, 'function': frame.name})
    # Only project-style identifier codes are safe; never dump str(DBError).
    code = getattr(error, 'code', None)
    if code is None and type(error) is ValueError:
        code = str(error)
    if not isinstance(code, str) or not re.fullmatch(r'[a-z][a-z0-9_]{2,100}', code):
        code = None
    args = getattr(getattr(error, 'orig', None), 'args', ())
    return {'error_type': type(error).__name__, 'safe_error_code': code,
            'driver_code': args[0] if args and type(args[0]) is int else None,
            'project_frames': frames}


def observe_transactions(original):
    """Log Worker-local transaction failures before its heartbeat catch hides them.

    Delegate acquisition, commit, rollback and release to the original context
    manager exactly once. Re-raise the same exception; do not retry any write.
    """
    @contextmanager
    def observed(*args, **kwargs):
        try:
            with original(*args, **kwargs) as session:
                yield session
        except Exception as error:
            try:
                print(json.dumps({
                    'event': 'worker_transaction_failed',
                    'thread_role': 'main' if current_thread() is main_thread() else 'background',
                    'diagnostic': diagnostic(error),
                    'automatic_retry': False,
                }, ensure_ascii=True), file=sys.stderr, flush=True)
            except Exception:
                pass  # Diagnostic output must not replace the original failure.
            raise
    return observed


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--config', default='configs/mysql_multi_user.local.toml')
    parser.add_argument('--execute', action='store_true',
                        help='Start the real Worker; existing queued jobs can call models.')
    args = parser.parse_args(argv)
    base = None
    stage = 'initialization'
    try:
        from card_migration_system.config import load_settings
        from card_migration_system.application.service import Service
        from sqlalchemy import text
        base = Service(load_settings(config_file=args.config))
        with base.engine.connect() as connection:
            connection.execute(text('SELECT 1')).scalar()
        if not args.execute:
            print(json.dumps({'status': 'diagnostic_check_passed',
                              'worker_started': False, 'model_calls': 0}), flush=True)
            return 0
        # Bypass the CLI's lossy formatter. The Worker now reports read-only
        # polling failures itself; do not monkeypatch business transactions.
        from card_migration_system.workers import migration as worker
        stage = 'worker_execution'
        print(json.dumps({'status': 'starting_real_worker',
                          'automatic_restart': False}), flush=True)
        result = worker.run_migration_worker(base)
        print(json.dumps(result, ensure_ascii=True), flush=True)
        return 0
    except KeyboardInterrupt:
        print(json.dumps({'status': 'interrupted', 'automatic_restart': False}), flush=True)
        return 130
    except Exception as error:
        chain = []
        seen = set()
        current = error
        while current is not None and id(current) not in seen:
            seen.add(id(current))
            chain.append(diagnostic(current))
            current = current.__cause__ or (
                None if current.__suppress_context__ else current.__context__)
        print(json.dumps({'status': 'blocked', 'stage': stage,
                          'diagnostics': chain, 'automatic_restart': False},
                         ensure_ascii=True), file=sys.stderr, flush=True)
        return 2
    finally:
        if base is not None:
            base.close()


if __name__ == '__main__':
    raise SystemExit(main())
