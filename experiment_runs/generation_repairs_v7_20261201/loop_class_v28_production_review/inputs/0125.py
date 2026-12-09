"""Operational presence, not run ownership or migration evidence; schema revision 0002."""
from sqlalchemy import Column, Float, Integer, MetaData, String, Table
from sqlalchemy.orm import registry

metadata = MetaData()
mapper = registry(metadata=metadata)
workers = Table("worker_health", metadata,
    Column("id", String(32), primary_key=True),
    Column("pid", Integer, nullable=False),
    Column("state", String(24), nullable=False),
    Column("run_id", String(32)),  # Informational only. worker_locks owns the run.
    Column("last_seen", Float, nullable=False),
    Column("binding_sha256", String(64), nullable=False))


class WorkerHealth: pass


mapper.map_imperatively(WorkerHealth, workers)


def publish_presence(engine, owner, pid, binding_sha256, *, state, last_seen):
    """Idempotent presence only; deliberately does not take the business mutex.

    A Worker owns its randomly generated row, not any job/quota/lease through
    this table. Re-publishing that row after an uncertain heartbeat commit is
    safe. Business transactions must continue using database.transaction().
    """
    values = dict(pid=pid, binding_sha256=binding_sha256, state=state,
                  run_id=None, last_seen=last_seen)
    with engine.begin() as connection:
        result = connection.execute(workers.update().where(workers.c.id == owner).values(**values))
        if result.rowcount == 0:
            connection.execute(workers.insert().values(id=owner, **values))
