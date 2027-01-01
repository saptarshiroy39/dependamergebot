from datetime import UTC, datetime
import hmac
import os
import secrets
from typing import Annotated, Literal
from urllib.parse import urlencode

from fastapi import APIRouter, Depends, Header, HTTPException, Request
from fastapi.responses import RedirectResponse
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from github import Auth, Github
import jwt
from pydantic import BaseModel, Field
from sizelib import time as st

from app.config import DEFAULT_DELAY_SECONDS, DEFAULT_METHOD, MAX_DELAY_SECONDS, SESSION_COOKIE, SESSION_TTL, STATE_COOKIE, STATE_TTL
from app.db import get_installation_settings, save_repo_settings, set_all_enabled
from app.worker import run_bot_scan

router = APIRouter(prefix="/api")
bearer = HTTPBearer(auto_error=False)


class RepoSettingsInput(BaseModel):
    repo_id: int = Field(gt=0)
    days: int = Field(ge=0, le=99)
    hours: int = Field(ge=0, le=23)
    minutes: int = Field(ge=0, le=59)
    seconds: int = Field(ge=0, le=59)
    method: Literal["squash", "merge", "rebase"] = DEFAULT_METHOD
    enabled: bool = True

    @property
    def total_seconds(self) -> int:
        return int(st.d(self.days) + st.h(self.hours) + st.m(self.minutes) + st.s(self.seconds))


def split_seconds(total: int) -> dict[str, int]:
    d, r = divmod(max(0, min(total, MAX_DELAY_SECONDS)), int(st.d(1)))
    h, r = divmod(r, int(st.h(1)))
    m, s = divmod(r, int(st.m(1)))
    return {"days": d, "hours": h, "minutes": m, "seconds": s}


def encode_cookie(data: dict, ttl: int) -> str:
    payload = {**data, "exp": int(datetime.now(UTC).timestamp()) + ttl}
    return jwt.encode(payload, os.environ["GITHUB_CLIENT_SECRET"], algorithm="HS256")


def decode_cookie(token: str | None) -> dict | None:
    if not token:
        return None
    try:
        return jwt.decode(token, os.environ["GITHUB_CLIENT_SECRET"], algorithms=["HS256"])
    except jwt.PyJWTError:
        return None


def _user_inst(token: str, inst_id: int):
    client = Github(auth=Auth.AppUserAuth(os.environ["GITHUB_CLIENT_ID"], os.environ["GITHUB_CLIENT_SECRET"], token))
    return next((i for i in client.get_user().get_installations() if i.id == inst_id), None)


@router.get("/setup")
def setup_redirect(installation_id: int):
    base = os.environ["FRONTEND_URL"].rstrip("/")
    nonce = secrets.token_urlsafe(16)
    params = urlencode({"client_id": os.environ["GITHUB_CLIENT_ID"], "redirect_uri": f"{base}/api/callback", "state": nonce})
    resp = RedirectResponse(f"https://github.com/login/oauth/authorize?{params}", 303)
    resp.set_cookie(STATE_COOKIE, encode_cookie({"n": nonce, "i": installation_id}, STATE_TTL), max_age=STATE_TTL, httponly=True, samesite="lax", secure=base.startswith("https://"))
    return resp


@router.get("/callback")
def oauth_callback(request: Request, code: str, state: str):
    saved = decode_cookie(request.cookies.get(STATE_COOKIE))
    if not saved or not hmac.compare_digest(saved["n"], state):
        raise HTTPException(400, "Invalid OAuth state.")
    inst_id = int(saved["i"])
    base = os.environ["FRONTEND_URL"].rstrip("/")
    token = Github().get_oauth_application(os.environ["GITHUB_CLIENT_ID"], os.environ["GITHUB_CLIENT_SECRET"]).get_access_token(code).token
    if not _user_inst(token, inst_id):
        raise HTTPException(403, "No access to this installation.")
    resp = RedirectResponse(f"{base}/settings", 303)
    resp.delete_cookie(STATE_COOKIE)
    resp.set_cookie(SESSION_COOKIE, encode_cookie({"t": token, "i": inst_id, "c": secrets.token_urlsafe(16)}, SESSION_TTL), max_age=SESSION_TTL, httponly=True, samesite="lax", secure=base.startswith("https://"))
    return resp


@router.get("/repos")
def list_repos(request: Request):
    sess = decode_cookie(request.cookies.get(SESSION_COOKIE))
    if not sess:
        raise HTTPException(401, "Not signed in.")
    inst_id = int(sess["i"])
    inst = _user_inst(sess["t"], inst_id)
    if not inst:
        raise HTTPException(403, "No access to this installation.")
    saved = get_installation_settings(inst_id)
    repos = []
    for r in sorted(inst.get_repos(), key=lambda x: x.full_name.lower()):
        secs, method, enabled = saved.get(r.id, (DEFAULT_DELAY_SECONDS, DEFAULT_METHOD, True))
        repos.append({"repo_id": r.id, "repo_full_name": r.full_name, **split_seconds(secs), "method": method, "enabled": enabled})
    return {"csrf": sess["c"], "repos": repos}


@router.post("/save")
def save_settings(payload: RepoSettingsInput, request: Request, x_csrf_token: str = Header("")):
    sess = decode_cookie(request.cookies.get(SESSION_COOKIE))
    if not sess:
        raise HTTPException(401, "Session expired.")
    if not hmac.compare_digest(x_csrf_token, sess["c"]):
        raise HTTPException(403, "Invalid CSRF token.")
    inst_id = int(sess["i"])
    inst = _user_inst(sess["t"], inst_id)
    repo = next((r for r in inst.get_repos() if r.id == payload.repo_id), None) if inst else None
    if not repo or not repo.permissions.push:
        raise HTTPException(403, "Write or admin access required.")
    save_repo_settings(repo.id, inst_id, repo.full_name, payload.total_seconds, payload.method, payload.enabled)
    return {"ok": True, "repo_full_name": repo.full_name, "merge_after_seconds": payload.total_seconds}


class ToggleAllInput(BaseModel):
    enabled: bool


@router.post("/toggle-all")
def toggle_all(payload: ToggleAllInput, request: Request, x_csrf_token: str = Header("")):
    sess = decode_cookie(request.cookies.get(SESSION_COOKIE))
    if not sess:
        raise HTTPException(401, "Session expired.")
    if not hmac.compare_digest(x_csrf_token, sess["c"]):
        raise HTTPException(403, "Invalid CSRF token.")
    inst_id = int(sess["i"])
    inst = _user_inst(sess["t"], inst_id)
    if not inst:
        raise HTTPException(403, "No access to this installation.")
    writable = [(r.id, r.full_name) for r in inst.get_repos() if r.permissions.push]
    set_all_enabled(inst_id, writable, payload.enabled, DEFAULT_DELAY_SECONDS, DEFAULT_METHOD)
    return {"ok": True, "enabled": payload.enabled, "count": len(writable)}


@router.get("/cron")
def cron(creds: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer)]):
    if not creds or not secrets.compare_digest(creds.credentials, os.environ["CRON_SECRET"]):
        raise HTTPException(401, "Unauthorized")
    return run_bot_scan()
