import secrets
import time
from typing import Annotated, Literal
from urllib.parse import urlencode

import jwt
from fastapi import APIRouter, Cookie, Depends, Header, HTTPException, Response
from fastapi.responses import RedirectResponse
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from github import Auth, Github
from pydantic import BaseModel, Field
from sizelib import time as st

from app.config import (
    APP_SLUG,
    CRON_SECRET,
    DEFAULT_DELAY_SECONDS,
    DEFAULT_METHOD,
    FRONTEND_URL,
    GITHUB_CLIENT_ID,
    GITHUB_CLIENT_SECRET,
    MAX_DELAY_SECONDS,
    SESSION_COOKIE,
    SESSION_TTL,
    STATE_COOKIE,
    STATE_TTL,
)
from app.db import get_installation_settings, save_repos, set_all_enabled
from app.worker import run_bot_scan

router = APIRouter(prefix="/api")
bearer = HTTPBearer(auto_error=False)
NO_STORE = frozendict({"Cache-Control": "private, no-store"})
COOKIE_OPTS = frozendict({"path": "/", "httponly": True, "samesite": "lax", "secure": FRONTEND_URL.startswith("https://")})

SessionCookie = Annotated[str | None, Cookie(alias=SESSION_COOKIE)]
StateCookie = Annotated[str | None, Cookie(alias=STATE_COOKIE)]
CsrfHeader = Annotated[str, Header(alias="X-CSRF-Token")]


class DelaySettingsInput(BaseModel):
    days: int = Field(ge=0, le=99)
    hours: int = Field(ge=0, le=23)
    minutes: int = Field(ge=0, le=59)
    seconds: int = Field(ge=0, le=59)
    method: Literal["squash", "merge", "rebase"] = DEFAULT_METHOD
    enabled: bool = True

    @property
    def total_seconds(self) -> int:
        return int(st.d(self.days) + st.h(self.hours) + st.m(self.minutes) + st.s(self.seconds))


class RepoSettingsInput(DelaySettingsInput):
    repo_id: int = Field(gt=0)


class ToggleAllInput(BaseModel):
    enabled: bool


def split_seconds(total: int) -> dict[str, int]:
    d, r = divmod(max(0, min(total, MAX_DELAY_SECONDS)), int(st.d(1)))
    h, r = divmod(r, int(st.h(1)))
    m, s = divmod(r, int(st.m(1)))
    return {"days": d, "hours": h, "minutes": m, "seconds": s}


def encode_cookie(data: dict, ttl: int) -> str:
    return jwt.encode({**data, "exp": int(time.time()) + ttl}, GITHUB_CLIENT_SECRET, algorithm="HS256")


def decode_cookie(token: str | None) -> dict | None:
    if not token:
        return None
    try:
        return jwt.decode(token, GITHUB_CLIENT_SECRET, algorithms=["HS256"])
    except jwt.PyJWTError:
        return None


def _user_inst(token: str, inst_id: int | None = None):
    insts = Github(auth=Auth.AppUserAuth(GITHUB_CLIENT_ID, GITHUB_CLIENT_SECRET, token)).get_user().get_installations()
    return next((i for i in insts if inst_id is None or i.id == inst_id), None)


def _require_session(dm_session: SessionCookie = None) -> dict:
    sess = decode_cookie(dm_session)
    if not sess:
        raise HTTPException(401, "Not signed in.", headers=NO_STORE)
    return sess


SessionDep = Annotated[dict, Depends(_require_session)]


def _require_inst(sess: dict):
    inst = _user_inst(sess["t"], int(sess["i"]))
    if not inst:
        raise HTTPException(403, "No access to this installation.", headers=NO_STORE)
    return inst


def _require_read(sess: SessionDep):
    return sess, _require_inst(sess)


def _require_write(sess: SessionDep, x_csrf_token: CsrfHeader = ""):
    if not secrets.compare_digest(x_csrf_token, sess["c"]):
        raise HTTPException(403, "Invalid CSRF token.", headers=NO_STORE)
    return _require_inst(sess)


def _writable(inst) -> list[tuple[int, str]]:
    return [(r.id, r.full_name) for r in inst.get_repos() if r.permissions.push]


ReadAuth = Annotated[tuple[dict, object], Depends(_require_read)]
WriteAuth = Annotated[object, Depends(_require_write)]


@router.get("/setup")
def setup_redirect(installation_id: int | None = None):
    nonce = secrets.token_urlsafe(16)
    params = urlencode({"client_id": GITHUB_CLIENT_ID, "redirect_uri": f"{FRONTEND_URL}/api/callback", "state": nonce})
    resp = RedirectResponse(f"https://github.com/login/oauth/authorize?{params}", 303, headers=NO_STORE)
    resp.set_cookie(STATE_COOKIE, encode_cookie({"n": nonce, "i": installation_id}, STATE_TTL), max_age=STATE_TTL, **COOKIE_OPTS)
    return resp


@router.get("/callback")
def oauth_callback(code: str, state: str, dm_state: StateCookie = None):
    saved = decode_cookie(dm_state)
    if not saved or not secrets.compare_digest(saved["n"], state):
        raise HTTPException(400, "Invalid OAuth state.")
    inst_id = int(saved["i"]) if saved.get("i") is not None else None
    token = Github().get_oauth_application(GITHUB_CLIENT_ID, GITHUB_CLIENT_SECRET).get_access_token(code).token
    inst = _user_inst(token, inst_id)
    if not inst:
        if inst_id is None:
            return RedirectResponse(f"https://github.com/apps/{APP_SLUG}/installations/new", 303)
        raise HTTPException(403, "No access to this installation.")
    resp = RedirectResponse(f"{FRONTEND_URL}/settings", 303, headers=NO_STORE)
    resp.set_cookie(SESSION_COOKIE, encode_cookie({"t": token, "i": inst.id, "c": secrets.token_urlsafe(16)}, SESSION_TTL), max_age=SESSION_TTL, **COOKIE_OPTS)
    return resp


@router.get("/repos")
def list_repos(auth: ReadAuth, response: Response):
    response.headers.update(NO_STORE)
    sess, inst = auth
    saved = get_installation_settings(inst.id)
    repos = []
    for r in sorted(inst.get_repos(), key=lambda x: x.full_name.lower()):
        secs, method, enabled = saved.get(r.id, (DEFAULT_DELAY_SECONDS, DEFAULT_METHOD, True))
        repos.append({"repo_id": r.id, "repo_full_name": r.full_name, **split_seconds(secs), "method": method, "enabled": enabled})
    return {"csrf": sess["c"], "repos": repos}


@router.post("/save")
def save_settings(payload: RepoSettingsInput, inst: WriteAuth):
    repo = next((r for r in inst.get_repos() if r.id == payload.repo_id), None)
    if not repo or not repo.permissions.push:
        raise HTTPException(403, "Write or admin access required.")
    save_repos(inst.id, [(repo.id, repo.full_name)], payload.total_seconds, payload.method, payload.enabled)
    return {"ok": True, "repo_full_name": repo.full_name, "merge_after_seconds": payload.total_seconds}


@router.post("/toggle-all")
def toggle_all(payload: ToggleAllInput, inst: WriteAuth):
    writable = _writable(inst)
    set_all_enabled(inst.id, writable, payload.enabled, DEFAULT_DELAY_SECONDS, DEFAULT_METHOD)
    return {"ok": True, "enabled": payload.enabled, "count": len(writable)}


@router.post("/save-all")
def save_all_settings(payload: DelaySettingsInput, inst: WriteAuth):
    writable = _writable(inst)
    save_repos(inst.id, writable, payload.total_seconds, payload.method, payload.enabled)
    return {"ok": True, "count": len(writable), "merge_after_seconds": payload.total_seconds}


@router.post("/logout")
def logout():
    resp = RedirectResponse("/", 303, headers=NO_STORE)
    resp.delete_cookie(SESSION_COOKIE, **COOKIE_OPTS)
    return resp


@router.get("/cron")
def cron(creds: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer)]):
    if not creds or not secrets.compare_digest(creds.credentials, CRON_SECRET):
        raise HTTPException(401, "Unauthorized")
    return run_bot_scan()
