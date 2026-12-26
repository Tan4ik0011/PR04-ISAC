BEGIN IMMEDIATE;
CREATE TABLE IF NOT EXISTS jobs (
    id TEXT PRIMARY KEY, profile TEXT, status TEXT, attempts INTEGER, elapsed REAL
);
CREATE INDEX IF NOT EXISTS jobs_status_elapsed ON jobs(status, elapsed);
PRAGMA user_version=1;
COMMIT;
