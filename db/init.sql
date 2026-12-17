CREATE TABLE IF NOT EXISTS incidents (
    incident_id TEXT PRIMARY KEY,
    duration_hours DOUBLE PRECISION NOT NULL,
    month INTEGER NOT NULL,
    n_steps INTEGER NOT NULL,
    assignment_group TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS models (
    activity TEXT PRIMARY KEY,
    share DOUBLE PRECISION,
    effect_hours DOUBLE PRECISION,
    ci_low DOUBLE PRECISION,
    ci_high DOUBLE PRECISION,
    placebo_effect_hours DOUBLE PRECISION,
    supported BOOLEAN,
    model TEXT
);

CREATE TABLE IF NOT EXISTS estimates (
    id BIGSERIAL PRIMARY KEY,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    activity TEXT,
    effect_hours DOUBLE PRECISION,
    ci_low DOUBLE PRECISION,
    ci_high DOUBLE PRECISION,
    supported BOOLEAN,
    latency_ms INTEGER,
    error TEXT
);
