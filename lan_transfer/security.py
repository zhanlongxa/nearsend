import secrets
from datetime import timedelta
from urllib.parse import urlencode
from urllib.parse import urlsplit

from flask import current_app, jsonify, request, session
from itsdangerous import BadSignature, URLSafeTimedSerializer

from .storage import get_or_create_secret, normalize_storage_name


def initialize_security(app):
    app.secret_key = app.config.get("SECRET_KEY") or get_or_create_secret("session_secret", lambda: secrets.token_urlsafe(48))
    app.config["ACCESS_TOKEN"] = app.config.get("ACCESS_TOKEN") or get_or_create_secret("access_token", lambda: secrets.token_urlsafe(24))
    app.permanent_session_lifetime = timedelta(hours=12)
    app.before_request(require_access)


def pairing_url(base_url):
    return base_url.rstrip("/") + "/#" + urlencode({"pair": current_app.config["ACCESS_TOKEN"]})


def _serializer():
    return URLSafeTimedSerializer(current_app.secret_key, salt="file-download-v1")


def download_token(filename):
    return _serializer().dumps(normalize_storage_name(filename))


def _valid_download_token(filename):
    try:
        return _serializer().loads(
            request.args.get("share", ""), max_age=current_app.config["SHARE_TTL_SECONDS"]
        ) == normalize_storage_name(filename)
    except BadSignature:
        return False


def require_access():
    if request.method == "OPTIONS":
        return None
    if request.method not in ("GET", "HEAD"):
        origin = request.headers.get("Origin")
        origins = {request.host_url.rstrip("/")}
        configured = urlsplit(current_app.config["PUBLIC_BASE_URL"])
        if configured.scheme and configured.netloc:
            origins.add(f"{configured.scheme}://{configured.netloc}")
        if origin and origin.rstrip("/") not in origins:
            return jsonify(error="不允许跨站操作"), 403
    protected = (
        (request.endpoint or "").startswith("api.")
        or request.endpoint == "static_pages.uploaded_file"
    )
    if not protected or request.endpoint in ("api.pair", "api.session_status"):
        return None
    if session.get("paired"):
        return None
    authorization = request.headers.get("Authorization", "")
    if authorization.startswith("Bearer ") and secrets.compare_digest(
        authorization[7:].encode("utf-8"), current_app.config["ACCESS_TOKEN"].encode("utf-8")
    ):
        return None
    if request.endpoint == "static_pages.uploaded_file" and request.method in ("GET", "HEAD"):
        if _valid_download_token(request.view_args["filename"]):
            return None
    return jsonify(error="请先扫描入口二维码或输入访问口令完成配对"), 401
