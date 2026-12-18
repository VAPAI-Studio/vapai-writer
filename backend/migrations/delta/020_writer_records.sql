CREATE TABLE IF NOT EXISTS writer_records (
    id VARCHAR(64) PRIMARY KEY,
    project_id UUID NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
    kind VARCHAR(30) NOT NULL,
    payload JSONB NOT NULL,
    created_at TIMESTAMPTZ DEFAULT now()
);
CREATE INDEX IF NOT EXISTS ix_writer_records_project_id ON writer_records(project_id);

CREATE TABLE IF NOT EXISTS writer_budget (
    period TEXT PRIMARY KEY, spent BIGINT NOT NULL CHECK (spent >= 0)
);
CREATE TABLE IF NOT EXISTS writer_usage (
    id TEXT PRIMARY KEY, period TEXT NOT NULL REFERENCES writer_budget(period),
    model TEXT NOT NULL, micros BIGINT NOT NULL, state TEXT NOT NULL,
    created_at TIMESTAMPTZ DEFAULT now()
);
