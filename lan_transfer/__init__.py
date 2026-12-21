import os
import sqlite3

from flask import Flask, jsonify, request
from werkzeug.exceptions import HTTPException

from .config import build_paths
from .routes import api_bp, static_bp
from .security import initialize_security
from .storage import ensure_storage_layout, migrate_existing_storage


def create_app(test_config=None):
    app = Flask(__name__, static_folder=None)
    app.config.update(
        STORAGE_PATHS=build_paths(),
        PUBLIC_BASE_URL=os.getenv("APP_PUBLIC_BASE_URL", "").strip(),
        ACCESS_TOKEN=os.getenv("APP_ACCESS_TOKEN", "").strip(),
        MAX_CONTENT_LENGTH=int(os.getenv("APP_MAX_UPLOAD_BYTES", str(128 * 1024 * 1024))),
        MAX_STORAGE_BYTES=int(os.getenv("APP_MAX_STORAGE_BYTES", str(2 * 1024 * 1024 * 1024))),
        MAX_UPLOAD_FILES=20,
        MAX_TEXT_LENGTH=65536,
        MAX_KEYWORD_LENGTH=80,
        SHARE_TTL_SECONDS=int(os.getenv("APP_SHARE_TTL_SECONDS", "3600")),
        SESSION_COOKIE_HTTPONLY=True,
        SESSION_COOKIE_SAMESITE="Strict",
        SESSION_COOKIE_SECURE=os.getenv("APP_COOKIE_SECURE", "0") == "1",
    )
    if test_config:
        app.config.update(test_config)
    app.json.ensure_ascii = False

    with app.app_context():
        ensure_storage_layout()
        migrate_existing_storage()
        initialize_security(app)

    app.register_blueprint(api_bp)
    app.register_blueprint(static_bp)

    @app.errorhandler(HTTPException)
    def http_error(error):
        return jsonify(error=error.description), error.code

    @app.errorhandler(OSError)
    def storage_error(error):
        app.logger.exception("存储操作失败")
        return jsonify(error="存储操作失败，请检查磁盘空间和目录权限"), 503

    app.register_error_handler(sqlite3.Error, storage_error)

    @app.after_request
    def security_headers(response):
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["Referrer-Policy"] = "no-referrer"
        response.headers["X-Frame-Options"] = "DENY"
        if request.path.startswith("/uploads/") and not request.args.get("share") and response.status_code == 200:
            response.headers["Cache-Control"] = "private, max-age=300"
        elif request.path.startswith(("/api/", "/uploads/")):
            response.headers["Cache-Control"] = "no-store"
        return response

    return app
