import psycopg

from app.config import DATABASE_URL


def _conn():
    return psycopg.connect(DATABASE_URL, prepare_threshold=0)


def save_repos(installation_id: int, repos: list[tuple[int, str]], seconds: int, method: str, enabled: bool) -> None:
    with _conn() as conn, conn.cursor() as cur:
        cur.executemany(
            """
            INSERT INTO repo_settings (repo_id, installation_id, repo_full_name, merge_after_seconds, merge_method, enabled, updated_at)
            VALUES (%s, %s, %s, %s, %s, %s, NOW())
            ON CONFLICT (repo_id) DO UPDATE SET
                installation_id = EXCLUDED.installation_id,
                repo_full_name = EXCLUDED.repo_full_name,
                merge_after_seconds = EXCLUDED.merge_after_seconds,
                merge_method = EXCLUDED.merge_method,
                enabled = EXCLUDED.enabled,
                updated_at = NOW()
            """,
            [(rid, installation_id, name, seconds, method, enabled) for rid, name in repos],
        )


def get_installation_settings(installation_id: int) -> dict[int, tuple[int, str, bool]]:
    with _conn() as conn:
        rows = conn.execute(
            "SELECT repo_id, merge_after_seconds, merge_method, enabled FROM repo_settings WHERE installation_id = %s",
            (installation_id,),
        ).fetchall()
    return {int(r[0]): (int(r[1]), str(r[2]), bool(r[3])) for r in rows}


def set_all_enabled(installation_id: int, repos: list[tuple[int, str]], enabled: bool, default_seconds: int, default_method: str) -> None:
    with _conn() as conn, conn.cursor() as cur:
        cur.executemany(
            """
            INSERT INTO repo_settings (repo_id, installation_id, repo_full_name, merge_after_seconds, merge_method, enabled, updated_at)
            VALUES (%s, %s, %s, %s, %s, %s, NOW())
            ON CONFLICT (repo_id) DO UPDATE SET
                installation_id = EXCLUDED.installation_id,
                repo_full_name = EXCLUDED.repo_full_name,
                enabled = EXCLUDED.enabled,
                updated_at = NOW()
            """,
            [(rid, installation_id, name, default_seconds, default_method, enabled) for rid, name in repos],
        )
