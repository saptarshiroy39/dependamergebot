CREATE TABLE IF NOT EXISTS repo_settings (
    repo_id BIGINT PRIMARY KEY,
    installation_id BIGINT NOT NULL,
    repo_full_name TEXT NOT NULL,
    merge_after_seconds INTEGER NOT NULL DEFAULT 259200
        CHECK (merge_after_seconds BETWEEN 0 AND 8639999),
    merge_method VARCHAR(10) NOT NULL DEFAULT 'squash'
        CHECK (merge_method IN ('squash', 'merge', 'rebase')),
    enabled BOOLEAN NOT NULL DEFAULT TRUE,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_repo_settings_installation
    ON repo_settings (installation_id);
