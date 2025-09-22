
CREATE TABLE IF NOT EXISTS api_guardian_findings (
	id TEXT PRIMARY KEY,
	service TEXT NOT NULL,
	endpoint TEXT NOT NULL,
	risk TEXT NOT NULL,
	evidence JSONB NOT NULL,
	suggested_fix TEXT,
	created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX IF NOT EXISTS idx_api_guardian_findings_service ON api_guardian_findings(service);
CREATE INDEX IF NOT EXISTS idx_api_guardian_findings_risk ON api_guardian_findings(risk);
