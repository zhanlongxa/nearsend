from flask import Flask

from .routes import api_bp, static_bp
from .storage import ensure_storage_layout, migrate_existing_storage


def create_app():
    app = Flask(__name__, static_folder=None)
    app.config["JSON_AS_ASCII"] = False

    ensure_storage_layout()
    migrate_existing_storage()

    app.register_blueprint(api_bp)
    app.register_blueprint(static_bp)
    return app
