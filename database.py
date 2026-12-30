"""Database transactions shared by SQLite development and PostgreSQL deployments."""
import os
import sqlite3
from contextlib import contextmanager
from pathlib import Path

ROOT = Path(__file__).resolve().parent

class Database:
    def __init__(self, url=None):
        self.url = url or os.environ.get("DATABASE_URL", "")
        self.pg = self.url.startswith(("postgres://", "postgresql://"))
        if self.url and not self.pg and not self.url.startswith("sqlite:///"):
            raise ValueError("DATABASE_URL must be a PostgreSQL or sqlite:/// URL")
        self.path = self.url[10:] if self.url.startswith("sqlite:///") else str(ROOT / "data" / "nimbus.db")
        if os.environ.get("APP_ENV") == "production" and not self.pg:
            raise RuntimeError("Production requires a PostgreSQL DATABASE_URL")

    @contextmanager
    def transaction(self, write=False):
        if self.pg:
            import psycopg
            from psycopg.rows import dict_row
            conn = psycopg.connect(self.url, row_factory=dict_row)
        else:
            Path(self.path).parent.mkdir(parents=True, exist_ok=True)
            conn = sqlite3.connect(self.path, timeout=30)
            conn.row_factory = sqlite3.Row
            conn.execute("PRAGMA foreign_keys=ON")
        db = Session(conn, self.pg)
        try:
            if self.pg and write:
                # Serialize placement, lifecycle, scaling and initialization across instances.
                db.execute("SELECT pg_advisory_xact_lock(73620841)")
            elif not self.pg and write:
                conn.execute("BEGIN IMMEDIATE")
            yield db
            conn.commit()
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()

class Session:
    def __init__(self, conn, pg):
        self.conn, self.pg = conn, pg

    def execute(self, sql, params=()):
        return self.conn.execute(sql.replace("?", "%s") if self.pg else sql, params)

    def all(self, sql, params=()):
        return [dict(row) for row in self.execute(sql, params).fetchall()]

    def one(self, sql, params=()):
        row = self.execute(sql, params).fetchone()
        return dict(row) if row else None

SCHEMA = [
    """CREATE TABLE IF NOT EXISTS settings (key TEXT PRIMARY KEY, value TEXT NOT NULL)""",
    """CREATE TABLE IF NOT EXISTS tenants (id TEXT PRIMARY KEY, name TEXT NOT NULL)""",
    """CREATE TABLE IF NOT EXISTS users (id TEXT PRIMARY KEY, username TEXT UNIQUE NOT NULL,
       password_hash TEXT NOT NULL, role TEXT NOT NULL, tenant_id TEXT REFERENCES tenants(id))""",
    """CREATE TABLE IF NOT EXISTS hosts (id TEXT PRIMARY KEY, name TEXT NOT NULL,
       cores INTEGER NOT NULL, ram INTEGER NOT NULL, vcpu INTEGER NOT NULL, powered INTEGER NOT NULL)""",
    """CREATE TABLE IF NOT EXISTS vms (id TEXT PRIMARY KEY, name TEXT NOT NULL,
       tenant_id TEXT NOT NULL REFERENCES tenants(id), host_id TEXT NOT NULL REFERENCES hosts(id),
       vcpu INTEGER NOT NULL, ram INTEGER NOT NULL, image TEXT NOT NULL, status TEXT NOT NULL,
       created DOUBLE PRECISION NOT NULL, group_id TEXT)""",
    """CREATE TABLE IF NOT EXISTS events (id TEXT PRIMARY KEY, ts DOUBLE PRECISION NOT NULL,
       kind TEXT NOT NULL, vm_id TEXT, tenant_id TEXT, host_id TEXT, detail TEXT NOT NULL,
       vcpu INTEGER NOT NULL DEFAULT 0, ram INTEGER NOT NULL DEFAULT 0)""",
    """CREATE TABLE IF NOT EXISTS scale_groups (id TEXT PRIMARY KEY, tenant_id TEXT NOT NULL REFERENCES tenants(id),
       name TEXT NOT NULL, image TEXT NOT NULL, vcpu INTEGER NOT NULL, ram INTEGER NOT NULL,
       threshold INTEGER NOT NULL, max_vms INTEGER NOT NULL, enabled INTEGER NOT NULL, demand DOUBLE PRECISION NOT NULL,
       last_scale DOUBLE PRECISION NOT NULL DEFAULT 0)""",
    """CREATE TABLE IF NOT EXISTS snapshots (id TEXT PRIMARY KEY, ts DOUBLE PRECISION NOT NULL,
       host_id TEXT NOT NULL, cpu_pct DOUBLE PRECISION NOT NULL, ram_pct DOUBLE PRECISION NOT NULL,
       powered INTEGER NOT NULL)""",
    "CREATE INDEX IF NOT EXISTS events_tenant_ts ON events(tenant_id, ts)",
    "CREATE INDEX IF NOT EXISTS events_vm_ts ON events(vm_id, ts)",
    "CREATE INDEX IF NOT EXISTS snapshots_ts ON snapshots(ts)",
]

