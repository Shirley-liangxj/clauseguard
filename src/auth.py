"""账号与会话：PBKDF2 口令散列 + HttpOnly Cookie 会话。

不引入第三方鉴权库，是因为这个项目只有"登录/登出/我是谁"三个动作；
换成 OAuth/JWT 也只需替换本文件。
"""
from __future__ import annotations

import hashlib
import hmac
import os

from fastapi import Request

from src import store

COOKIE = "cg_session"
ROUNDS = 120_000


def hash_password(password: str, salt: str | None = None) -> str:
    salt = salt or os.urandom(16).hex()
    digest = hashlib.pbkdf2_hmac("sha256", password.encode(), bytes.fromhex(salt), ROUNDS).hex()
    return f"pbkdf2${ROUNDS}${salt}${digest}"


def verify_password(password: str, stored: str) -> bool:
    try:
        algo, rounds, salt, digest = stored.split("$")
        calc = hashlib.pbkdf2_hmac("sha256", password.encode(), bytes.fromhex(salt), int(rounds)).hex()
        return hmac.compare_digest(calc, digest)
    except Exception:
        return False


def current_user(request: Request) -> dict | None:
    return store.user_by_token(request.cookies.get(COOKIE, ""))


def login(email: str, password: str) -> tuple[str | None, str]:
    """返回 (token, 错误信息)。"""
    user = store.get_user_by_email(email)
    if not user or not verify_password(password, user["pw_hash"]):
        return None, "邮箱或密码不对"
    return store.create_session(user["id"]), ""


def register(email: str, password: str, name: str, company: str = "", role: str = "") -> tuple[str | None, str]:
    email = (email or "").strip().lower()
    if "@" not in email or len(email) < 6:
        return None, "邮箱格式不对"
    if len(password) < 6:
        return None, "密码至少 6 位"
    if not name.strip():
        return None, "名字不能为空"
    if store.get_user_by_email(email):
        return None, "这个邮箱已经注册过了"
    user = store.create_user(email, name.strip(), hash_password(password), company, role)
    return store.create_session(user["id"]), ""
