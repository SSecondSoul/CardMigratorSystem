"""Database outages stop execution, without error-path writes or paid retries."""
from datetime import datetime,timezone
import json
from pathlib import Path
import re
import sqlite3
import traceback
from uuid import uuid4

from sqlalchemy.exc import SQLAlchemyError


RECORDING_FAILED='migration_failure_recording_failed'
LOCK_ERRORS=frozenset(('mysql_transaction_lock_unavailable',
    'mysql_transaction_lock_release_failed','mysql_transaction_connection_lost'))


def database_failure(error):
    return (isinstance(error,(SQLAlchemyError,sqlite3.Error)) or
        (type(error) is ValueError and str(error) in LOCK_ERRORS))


def recording_failed(error):
    return RECORDING_FAILED in getattr(error,'__notes__',())


def safe_diagnostic(error):
    # Deliberately omit SQL, messages, parameters, locals, prompts and secrets.
    code=getattr(error,'code',None)
    if code is None and type(error) is ValueError:code=str(error)
    if not isinstance(code,str) or not re.fullmatch('[a-z][a-z0-9_]{2,100}',code):code=None
    args=getattr(getattr(error,'orig',None),'args',())
    root=Path(__file__).resolve().parents[1]
    frames=[]
    for frame in traceback.extract_tb(error.__traceback__):
        path=Path(frame.filename).resolve()
        if path.is_relative_to(root):
            frames.append({'file':path.relative_to(root).as_posix(),
                'line':frame.lineno,'function':frame.name})
    return {'error_type':type(error).__name__,'safe_error_code':code,
        'driver_code':args[0] if args and type(args[0]) is int else None,
        'project_frames':frames}


def record_interruption(storage,key,error):
    """Write a local immutable incident via existing Storage; never touch DB.

    This is infrastructure evidence, not a failed quality verdict or a replay
    authorization. The original database row and graph checkpoint stay intact.
    """
    if not isinstance(key,str) or not re.fullmatch('[0-9a-f]{32}',key):
        raise ValueError('invalid_incident_job_id')
    chain=[]
    seen=set()
    current=error
    while current is not None and id(current) not in seen and len(chain)<8:
        seen.add(id(current));chain.append(safe_diagnostic(current))
        current=current.__cause__ or (None if current.__suppress_context__ else current.__context__)
    value={'schema_version':1,'migration_id':key,
        'recorded_at':datetime.now(timezone.utc).isoformat(),
        'kind':'execution_interrupted_not_quality_verdict','diagnostics':chain,
        'failure_recording_failed':recording_failed(error),
        'automatic_retry':False,'automatic_restart':False,
        'resume_requires_ledger_checkpoint_and_binding_review':True}
    relative='worker-incidents/'+key+'/'+uuid4().hex+'.json'
    fingerprint=storage.put(relative,json.dumps(value,ensure_ascii=True,
        sort_keys=True,indent=2,allow_nan=False).encode())
    return {'relative_path':relative,'sha256':fingerprint}
