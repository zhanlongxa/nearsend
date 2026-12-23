import io
import secrets

from flask import Blueprint, current_app, jsonify, request, send_file, session
from werkzeug.exceptions import BadRequest

from ..services.items import (
    build_config_payload, build_item_response, create_text_item,
    create_uploaded_items, delete_item, list_item_responses, public_base_url, qr_target,
)
from ..services.qr import build_qr_bytes
from ..storage import get_item


api_bp = Blueprint("api", __name__)


def json_object():
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        raise BadRequest("请求内容必须是 JSON 对象")
    return data


def string_field(data, key, limit, required=False):
    value = data.get(key, "")
    if not isinstance(value, str):
        raise BadRequest(f"{key} 必须是字符串")
    try:
        value.encode("utf-8")
    except UnicodeError as error:
        raise BadRequest(f"{key} 包含无效字符") from error
    value = value.strip()
    if (required and not value) or len(value) > limit or "\x00" in value:
        raise BadRequest(f"{key} 不能为空且长度不能超过 {limit}" if required else f"{key} 长度不能超过 {limit}")
    return value


@api_bp.get("/api/session")
def session_status():
    return jsonify(paired=bool(session.get("paired")))


@api_bp.post("/api/pair")
def pair():
    token = string_field(json_object(), "token", 256, required=True)
    if not secrets.compare_digest(token.encode("utf-8"), current_app.config["ACCESS_TOKEN"].encode("utf-8")):
        return jsonify(error="访问口令不正确"), 401
    session.clear()
    session.permanent = True
    session["paired"] = True
    return jsonify(paired=True)


@api_bp.get("/api/config")
def get_config():
    return jsonify(build_config_payload())


@api_bp.get("/api/items")
def get_items():
    return jsonify(items=list_item_responses(public_base_url()))


@api_bp.delete("/api/items/<item_id>")
def delete_item_route(item_id):
    if not delete_item(item_id):
        return jsonify(error="记录不存在"), 404
    return jsonify(ok=True, id=item_id)


@api_bp.get("/api/items/<item_id>/qr")
def item_qr(item_id):
    item = get_item(item_id)
    if item is None:
        return jsonify(error="记录不存在"), 404
    return send_file(io.BytesIO(build_qr_bytes(qr_target(item, public_base_url()))), mimetype="image/png", max_age=0)


@api_bp.post("/upload")
def upload_file():
    files = request.files.getlist("files") or request.files.getlist("file")
    files = [file for file in files if file.filename]
    if not files or len(files) > current_app.config["MAX_UPLOAD_FILES"]:
        raise BadRequest(f"请选择 1 到 {current_app.config['MAX_UPLOAD_FILES']} 个文件")
    for file in files:
        if len(file.filename) > 1024 or any(character in file.filename for character in ("\r", "\n", "\x00")):
            raise BadRequest("文件名过长或包含无效字符")
    keyword = string_field(request.form, "keyword", current_app.config["MAX_KEYWORD_LENGTH"])
    items = create_uploaded_items(files, keyword)
    base = public_base_url()
    responses = [build_item_response(item, base) for item in items]
    first = responses[0]
    return jsonify(count=len(items), fileUrl=first["fileUrl"], qrCodeUrl=first["qrCodeUrl"], item=first, items=responses)


@api_bp.post("/generate_text_qr")
def generate_text_qr():
    data = json_object()
    text = string_field(data, "text", current_app.config["MAX_TEXT_LENGTH"], required=True)
    keyword = string_field(data, "keyword", current_app.config["MAX_KEYWORD_LENGTH"])
    response = build_item_response(create_text_item(text, keyword), public_base_url())
    return jsonify(textUrl=response["fileUrl"], qrCodeUrl=response["qrCodeUrl"], qrTargetUrl=response["qrTargetUrl"], item=response)
