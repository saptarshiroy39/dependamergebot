import os
import secrets
import time
from typing import Annotated, Literal
from urllib.parse import urlencode

from fastapi import APIRouter, Depends, Header, HTTPException, Request, Response
from fastapi.responses import RedirectResponse
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from github import Auth, Github
import jwt
from pydantic import BaseModel, Field
from sizelib import time as st

from app.config import DEFAULT_DELAY_SECONDS, DEFAULT_METHOD, MAX_DELAY_SECONDS, SESSION_COOKIE, SESSION_TTL, STATE_COOKIE, STATE_TTL
from app.db import get_installation_settings, save_repos, set_all_enabled
from app.worker import run_bot_scan

router = APIRouter(prefix="/api")
bearer = HTTPBearer(auto_error=False)
NO_STORE = {"Cache-Control": "private, no-store"}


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
    return jwt.encode({**data, "exp": int(time.time()) + ttl}, os.environ["GITHUB_CLIENT_SECRET"], algorithm="HS256")


def decode_cookie(token: str | None) -> dict | None:
    if not token:
        return None
    try:
        return jwt.decode(token, os.environ["GITHUB_CLIENT_SECRET"], algorithms=["HS256"])
    except jwt.PyJWTError:
        return None


def _user_inst(token: str, inst_id: int | None):
    insts = Github(auth=Auth.AppUserAuth(os.environ["GITHUB_CLIENT_ID"], os.environ["GITHUB_CLIENT_SECRET"], token)).get_user().get_installations()
    return next((i for i in insts if inst_id is None or i.id == inst_id), None)


def _auth_inst(request: Request, csrf_token: str | None = None):
    sess = decode_cookie(request.cookies.get(SESSION_COOKIE))
    if not sess:
        raise HTTPException(401, "Not signed in.", headers=NO_STORE)
    if csrf_token is not None and not secrets.compare_digest(csrf_token, sess["c"]):
        raise HTTPException(403, "Invalid CSRF token.", headers=NO_STORE)
    inst = _user_inst(sess["t"], int(sess["i"]))
    if not inst:
        raise HTTPException(403, "No access to this installation.", headers=NO_STORE)
    return sess, inst


@router.get("/setup")
def setup_redirect(installation_id: int | None = None):
    base = os.environ["FRONTEND_URL"].rstrip("/")
    nonce = secrets.token_urlsafe(16)
    params = urlencode({"client_id": os.environ["GITHUB_CLIENT_ID"], "redirect_uri": f"{base}/api/callback", "state": nonce})
    resp = RedirectResponse(f"https://github.com/login/oauth/authorize?{params}", 303, headers=NO_STORE)
    resp.set_cookie(STATE_COOKIE, encode_cookie({"n": nonce, "i": installation_id}, STATE_TTL), max_age=STATE_TTL, httponly=True, samesite="lax", secure=base.startswith("https://"))
    return resp


@router.get("/callback")
def oauth_callback(request: Request, code: str, state: str):
    saved = decode_cookie(request.cookies.get(STATE_COOKIE))
    if not saved or not secrets.compare_digest(saved["n"], state):
        raise HTTPException(400, "Invalid OAuth state.")
    inst_id = int(saved["i"]) if saved.get("i") is not None else None
    base = os.environ["FRONTEND_URL"].rstrip("/")
    token = Github().get_oauth_application(os.environ["GITHUB_CLIENT_ID"], os.environ["GITHUB_CLIENT_SECRET"]).get_access_token(code).token
    inst = _user_inst(token, inst_id)
    if not inst:
        if inst_id is None:
            return RedirectResponse("https://github.com/apps/dependamergebot/installations/new", 303)
        raise HTTPException(403, "No access to this installation.")
    resp = RedirectResponse(f"{base}/settings", 303, headers=NO_STORE)
    resp.set_cookie(SESSION_COOKIE, encode_cookie({"t": token, "i": inst.id, "c": secrets.token_urlsafe(16)}, SESSION_TTL), max_age=SESSION_TTL, httponly=True, samesite="lax", secure=base.startswith("https://"))
    return resp


@router.get("/repos")
def list_repos(request: Request, response: Response):
    response.headers.update(NO_STORE)
    sess, inst = _auth_inst(request)
    saved = get_installation_settings(inst.id)
    repos = []
    for r in sorted(inst.get_repos(), key=lambda x: x.full_name.lower()):
        secs, method, enabled = saved.get(r.id, (DEFAULT_DELAY_SECONDS, DEFAULT_METHOD, True))
        repos.append({"repo_id": r.id, "repo_full_name": r.full_name, **split_seconds(secs), "method": method, "enabled": enabled})
    return {"csrf": sess["c"], "repos": repos}


@router.post("/save")
def save_settings(payload: RepoSettingsInput, request: Request, x_csrf_token: str = Header("")):
    _, inst = _auth_inst(request, x_csrf_token)
    repo = next((r for r in inst.get_repos() if r.id == payload.repo_id), None)
    if not repo or not repo.permissions.push:
        raise HTTPException(403, "Write or admin access required.")
    save_repos(inst.id, [(repo.id, repo.full_name)], payload.total_seconds, payload.method, payload.enabled)
    return {"ok": True, "repo_full_name": repo.full_name, "merge_after_seconds": payload.total_seconds}


@router.post("/toggle-all")
def toggle_all(payload: ToggleAllInput, request: Request, x_csrf_token: str = Header("")):
    _, inst = _auth_inst(request, x_csrf_token)
    writable = [(r.id, r.full_name) for r in inst.get_repos() if r.permissions.push]
    set_all_enabled(inst.id, writable, payload.enabled, DEFAULT_DELAY_SECONDS, DEFAULT_METHOD)
    return {"ok": True, "enabled": payload.enabled, "count": len(writable)}


@router.post("/save-all")
def save_all_settings(payload: DelaySettingsInput, request: Request, x_csrf_token: str = Header("")):
    _, inst = _auth_inst(request, x_csrf_token)
    writable = [(r.id, r.full_name) for r in inst.get_repos() if r.permissions.push]
    save_repos(inst.id, writable, payload.total_seconds, payload.method, payload.enabled)
    return {"ok": True, "count": len(writable), "merge_after_seconds": payload.total_seconds}


@router.post("/logout")
def logout():
    resp = RedirectResponse("/", 303, headers=NO_STORE)
    resp.delete_cookie(SESSION_COOKIE, path="/", httponly=True, samesite="lax", secure=os.environ["FRONTEND_URL"].startswith("https://"))
    return resp


@router.get("/cron")
def cron(creds: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer)]):
    if not creds or not secrets.compare_digest(creds.credentials, os.environ["CRON_SECRET"]):
        raise HTTPException(401, "Unauthorized")
    return run_bot_scan()
