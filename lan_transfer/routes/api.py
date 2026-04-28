from flask import Blueprint, jsonify, request

from ..storage import secure_unicode_filename
from ..services.items import (
    build_config_payload,
    build_file_url,
    build_item_response,
    create_item_from_uploaded_file,
    create_text_item,
    delete_item,
    list_item_responses,
)

api_bp = Blueprint("api", __name__)


@api_bp.route("/api/config", methods=["GET"])
def get_config():
    current_host = request.host.split(":")[0]
    current_port = request.environ.get("SERVER_PORT", "5001")
    return jsonify(build_config_payload(request.url_root, current_host, current_port))


@api_bp.route("/api/items", methods=["GET"])
def get_items():
    return jsonify({"items": list_item_responses(request.url_root)})


@api_bp.route("/api/items/<item_id>", methods=["DELETE"])
def delete_item_route(item_id):
    if not delete_item(item_id):
        return jsonify({"error": "Item not found"}), 404
    return jsonify({"ok": True, "id": item_id})


@api_bp.route("/upload", methods=["POST"])
def upload_file():
    files = request.files.getlist("files")
    if not files and "file" in request.files:
        files = [request.files["file"]]

    files = [single_file for single_file in files if single_file and single_file.filename]
    keyword = secure_unicode_filename(request.form.get("keyword", "").strip())
    if not files:
        return jsonify({"error": "No selected files"}), 400

    created_items = [
        create_item_from_uploaded_file(single_file, keyword, request.url_root)
        for single_file in files
    ]
    first_item = created_items[0]

    return jsonify(
        {
            "count": len(created_items),
            "fileUrl": build_file_url(first_item["stored_name"], request.url_root),
            "qrCodeUrl": build_file_url(first_item["qr_name"], request.url_root),
            "item": build_item_response(first_item, request.url_root),
            "items": [build_item_response(item, request.url_root) for item in created_items],
        }
    )


@api_bp.route("/generate_text_qr", methods=["POST"])
def generate_text_qr():
    data = request.get_json(silent=True) or {}
    text = data.get("text", "").strip()
    keyword = secure_unicode_filename(data.get("keyword", "").strip())
    if not text:
        return jsonify({"error": "No text provided"}), 400

    item = create_text_item(text, keyword, request.url_root)
    return jsonify(
        {
            "textUrl": build_file_url(item["stored_name"], request.url_root),
            "qrCodeUrl": build_file_url(item["qr_name"], request.url_root),
            "qrTargetUrl": item.get("qr_target_url", build_file_url(item["stored_name"], request.url_root)),
            "item": build_item_response(item, request.url_root),
        }
    )
