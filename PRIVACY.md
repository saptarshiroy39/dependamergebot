# Privacy Policy — `dependamergebot`

Last updated: 2027-01-01

`dependamergebot` is a free, open-source GitHub App that automatically merges pull requests opened by `dependabot[bot]` after a configurable delay.

## Data We Store

When you install the app, only the minimal metadata required to schedule and merge Dependabot PRs is stored in Neon Postgres:

- **Repository settings:** GitHub `repo_id`, `installation_id`, `repo_full_name`, `merge_after_seconds`, `merge_method`, `enabled`, and `updated_at`.
- **Session cookie:** A signed, `HttpOnly` browser cookie stores your short-lived GitHub user OAuth token for up to 30 minutes (never saved in the database or HTML form).

## Data We Do Not Store

- Repository source code, diffs, or commit contents.
- Private emails, passwords, or personal access tokens.
- Non-Dependabot pull requests or issue comment bodies.

## Data Retention & Deletion

When you remove a repository from the app or uninstall `dependamergebot`, all associated rows are deleted immediately via database cascade (`ON DELETE CASCADE`).

## Security

- All GitHub API calls use short-lived GitHub App installation access tokens with minimal permissions (`Pull requests`, `Contents`, `Metadata` only).
- All settings saves require a verified OAuth state nonce, CSRF token, and installation ownership check.
- Database traffic uses TLS (`sslmode=require`).

## Contact

For questions or removal requests, open an issue at https://github.com/saptarshiroy39/dependamergebot/issues.
