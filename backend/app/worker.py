from datetime import UTC, datetime

from github import Auth, GithubException, GithubIntegration
from github.PaginatedList import PaginatedList
from github.Repository import Repository

from app.config import DEFAULT_DELAY_SECONDS, DEFAULT_METHOD, GITHUB_APP_ID, GITHUB_PRIVATE_KEY
from app.db import get_installation_settings


def _checks_passed(repo, sha: str) -> bool:
    commit = repo.get_commit(sha)
    if any(r.status != "completed" or r.conclusion not in {"success", "neutral", "skipped"} for r in commit.get_check_runs()):
        return False
    status = commit.get_combined_status()
    return status.total_count == 0 or status.state == "success"


def smart_merge(pr, preferred_method: str = DEFAULT_METHOD) -> bool:
    for method in dict.fromkeys([preferred_method, "squash", "merge", "rebase"]):
        try:
            if pr.merge(sha=pr.head.sha, merge_method=method).merged:
                return True
        except GithubException as exc:
            if exc.status != 405:
                return False
    return False


def run_bot_scan() -> dict[str, int]:
    gi = GithubIntegration(auth=Auth.AppAuth(GITHUB_APP_ID, GITHUB_PRIVATE_KEY))
    now, scanned, merged = datetime.now(UTC), 0, 0
    try:
        for inst in gi.get_installations():
            settings_map = get_installation_settings(inst.id)
            g = gi.get_github_for_installation(inst.id)
            repos = PaginatedList(Repository, g.requester, "/installation/repositories", None, list_item="repositories")

            for repo in repos:
                target_seconds, preferred, enabled = settings_map.get(repo.id, (DEFAULT_DELAY_SECONDS, DEFAULT_METHOD, True))
                if not enabled:
                    continue
                for pr in repo.get_pulls(state="open"):
                    if not pr.user or pr.user.login != "dependabot[bot]" or pr.user.type != "Bot" or pr.draft:
                        continue
                    scanned += 1
                    is_old_pr = pr.created_at < inst.created_at
                    if (is_old_pr or (now - pr.created_at).total_seconds() >= target_seconds) and pr.mergeable is True and pr.mergeable_state == "clean" and _checks_passed(repo, pr.head.sha):
                        merged += int(smart_merge(pr, preferred))
    finally:
        gi.close()
    return {"scanned": scanned, "merged": merged}
