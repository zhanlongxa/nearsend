import os

from flask import Blueprint, abort, send_from_directory

from ..config import get_paths, get_resource_path
from ..storage import get_item_by_filename, normalize_storage_name

static_bp = Blueprint("static_pages", __name__)


def frontend_dist_dir():
    candidates = [
        get_resource_path(os.path.join("frontend", "dist")),
        get_resource_path("."),
    ]
    for candidate in candidates:
        if os.path.exists(os.path.join(candidate, "index.html")):
            return candidate
    return candidates[0]


@static_bp.route("/")
def index():
    dist_dir = frontend_dist_dir()
    index_path = os.path.join(dist_dir, "index.html")
    if os.path.exists(index_path):
        return send_from_directory(dist_dir, "index.html")

    return (
        "前端页面尚未构建，请先在 frontend 目录执行 npm ci && npm run build。",
        503,
    )


@static_bp.route("/<path:filename>")
def root_files(filename):
    # 处理像 /app_icon.png, /favicon.ico 这样的根目录静态文件
    dist_dir = frontend_dist_dir()
    file_path = os.path.join(dist_dir, filename)
    if os.path.isfile(file_path):
        return send_from_directory(dist_dir, filename)
    return "Not found", 404


@static_bp.route("/assets/<path:path>")
def assets(path):
    dist_dir = frontend_dist_dir()
    assets_dir = os.path.join(dist_dir, "assets")
    if not os.path.exists(assets_dir):
        assets_dir = get_resource_path("assets")
    return send_from_directory(assets_dir, path)


@static_bp.route("/uploads/<path:filename>")
def uploaded_file(filename):
    normalized = normalize_storage_name(filename)
    item = get_item_by_filename(normalized)
    if item is None or not normalized.startswith("files/"):
        abort(404)
    inline = item["kind"] in ("image", "text")
    response = send_from_directory(
        get_paths().files_folder, normalized[len("files/"):],
        as_attachment=not inline,
        mimetype=item.get("mime_type", "application/octet-stream"),
        download_name=item["original_name"],
    )
    response.headers["Content-Security-Policy"] = "default-src 'none'; sandbox"
    return response
