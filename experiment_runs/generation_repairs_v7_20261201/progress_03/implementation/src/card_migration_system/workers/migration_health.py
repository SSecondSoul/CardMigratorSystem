"""Bounded presence recovery, independent of job/quota transaction locks.

Presence is not ownership: the existing OS execution guard and business mutex
remain authoritative. Failed presence pauses new job dispatch; an in-flight
job is allowed to preserve its response/receipts without interruption.
"""
import json
import os
import sys
from threading import Event, RLock, Thread
import time
from uuid import uuid4

from ..application.service import ServiceError
from ..persistence.worker_health import publish_presence


def safe_failure(error):
    args = getattr(getattr(error, 'orig', None), 'args', ())
    return {'error_type': type(error).__name__,
            'driver_code': args[0] if args and type(args[0]) is int else None}


def report_event(event, **fields):
    # No arbitrary exception messages, SQL, parameters, source or credentials.
    try:
        print(json.dumps({'event': event, **fields}, ensure_ascii=True),
              file=sys.stderr, flush=True)
    except Exception:
        pass  # A broken terminal must not mask the original operational failure.


class MigrationHeartbeat:
    def __init__(self, engine, identity, *, interval=5, max_failures=3,
                 stale_after=25, clock=time.monotonic):
        if not 0 < interval < stale_after or type(max_failures) is not int or max_failures < 1:
            raise ValueError('invalid_migration_heartbeat_policy')
        self.engine, self.identity = engine, identity
        self.interval, self.max_failures, self.stale_after = interval, max_failures, stale_after
        self.clock = clock
        self.owner, self.pid = uuid4().hex, os.getpid()
        self.started_at, self.last_success = clock(), None
        self.failures, self.last_error = 0, None
        self.stop, self.failed = Event(), Event()
        self.lock = RLock()
        self.thread = Thread(target=self._loop, name='cardmig-migration-heartbeat', daemon=True)

    def _expired(self):
        reference = self.last_success if self.last_success is not None else self.started_at
        return self.clock() - reference >= self.stale_after

    def tick(self):
        with self.lock:
            if self.failed.is_set() or self._expired():
                self.failed.set()
                return
        attempted_at = self.clock()
        try:
            publish_presence(self.engine, self.owner, self.pid, self.identity,
                             state='migration_worker', last_seen=time.time())
        except Exception as error:
            with self.lock:
                self.failures += 1
                self.last_error = error
                if self.failures >= self.max_failures or self._expired():
                    self.failed.set()
                failures, fatal = self.failures, self.failed.is_set()
            report_event('migration_heartbeat_write_failed', failures=failures,
                         dispatch_paused=True, fatal=fatal, **safe_failure(error))
        else:
            with self.lock:
                # A slow commit cannot revive already expired presence.
                if self.failed.is_set() or self._expired():
                    self.failed.set()
                    return
                recovered = self.failures > 0
                self.last_success, self.failures, self.last_error = attempted_at, 0, None
            if recovered:
                report_event('migration_heartbeat_recovered', dispatch_paused=False)

    def can_claim(self):
        with self.lock:
            if self._expired():
                self.failed.set()
            return (self.last_success is not None and not self.failed.is_set()
                    and self.failures == 0 and not self.stop.is_set())

    def require_not_failed(self):
        with self.lock:
            if self._expired():
                self.failed.set()
            if self.failed.is_set():
                raise ServiceError('migration_heartbeat_unavailable') from self.last_error

    def _loop(self):
        while not self.stop.wait(self.interval):
            self.tick()
            if self.failed.is_set():
                return

    def __enter__(self):
        self.tick()  # No job may start before a confirmed first heartbeat.
        self.thread.start()
        return self

    def __exit__(self, *_):
        self.stop.set()
        self.thread.join()  # DB pool/driver timeouts bound pending heartbeat I/O.
        try:
            publish_presence(self.engine, self.owner, self.pid, self.identity,
                             state='stopped', last_seen=time.time())
        except Exception as error:
            # Presence will expire. Do not replace a job/heartbeat failure with
            # a cleanup exception, or retry any business/model operation.
            report_event('migration_heartbeat_cleanup_failed', **safe_failure(error))
