import mimetypes
import os
import re
import uuid
from datetime import datetime
from urllib.parse import quote

from ..config import PATHS
from ..storage import (
    add_item_record,
    delete_item_files,
    ensure_prefixed_path,
    load_items,
    normalize_storage_name,
    resolve_storage_path,
    save_items,
    secure_unicode_filename,
)
from .network import guess_lan_ip
from .qr import build_qr_data_url, save_qr_for_url


TEXT_EXTENSIONS = {".txt", ".md", ".json", ".log", ".csv"}
HTTP_URL_PATTERN = re.compile(r"^https?://\S+$", re.IGNORECASE)
WWW_URL_PATTERN = re.compile(r"^www\.\S+\.\S+$", re.IGNORECASE)


def build_file_url(filename, url_root):
    normalized = normalize_storage_name(filename)
    if not normalized:
        return f"{url_root}uploads/"

    segments = [segment for segment in normalized.split("/") if segment]
    path_safe = "/".join(quote(segment, safe="") for segment in segments)
    return f"{url_root}uploads/{path_safe}"


def build_config_payload(url_root, current_host, current_port):
    lan_ip = guess_lan_ip()
    lan_url = f"http://{lan_ip}:{current_port}/"
    if current_host not in ["127.0.0.1", "localhost"]:
        lan_url = url_root

    return {
        "lanUrl": lan_url,
        "entryQrDataUrl": build_qr_data_url(lan_url),
    }


def detect_item_kind(filename, mime_type):
    if mime_type and mime_type.startswith("image/"):
        return "image"

    ext = os.path.splitext(filename)[1].lower()
    if ext in TEXT_EXTENSIONS:
        return "text"
    return "file"


def normalize_text_link(text):
    value = text.strip()
    if HTTP_URL_PATTERN.match(value):
        return value
    if WWW_URL_PATTERN.match(value):
        return f"https://{value}"
    return ""


def create_item_from_uploaded_file(uploaded_file, keyword, url_root):
    safe_name = secure_unicode_filename(uploaded_file.filename) or f"file-{uuid.uuid4()}"
    stored_name = f"{keyword + '-' if keyword else ''}{uuid.uuid4()}-{safe_name}"
    file_path = os.path.join(PATHS.files_folder, stored_name)
    uploaded_file.save(file_path)

    mime_type, _ = mimetypes.guess_type(stored_name)
    kind = detect_item_kind(stored_name, mime_type)
    size = os.path.getsize(file_path)
    file_storage_name = f"files/{stored_name}"
    file_url = build_file_url(file_storage_name, url_root)
    qr_name = save_qr_for_url(file_url, prefix=(keyword or "file"))
    text_preview = read_text_preview(file_path) if kind == "text" else ""

    item = {
        "id": str(uuid.uuid4()),
        "kind": kind,
        "keyword": keyword,
        "original_name": safe_name,
        "stored_name": file_storage_name,
        "qr_name": qr_name,
        "size_readable": f"{round(size / 1024, 2)} KB",
        "created_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "text_preview": text_preview,
    }
    add_item_record(item)
    return item


def create_text_item(text, keyword, url_root):
    safe_prefix = keyword if keyword else "text"
    text_name = f"{safe_prefix}-{uuid.uuid4()}.txt"
    text_path = os.path.join(PATHS.files_folder, text_name)
    with open(text_path, "w", encoding="utf-8") as text_file:
        text_file.write(text)

    stored_name = f"files/{text_name}"
    text_url = build_file_url(stored_name, url_root)
    qr_target_url = normalize_text_link(text) or text_url
    qr_name = save_qr_for_url(qr_target_url, prefix=safe_prefix)
    size = os.path.getsize(text_path)

    item = {
        "id": str(uuid.uuid4()),
        "kind": "text",
        "keyword": keyword,
        "original_name": text_name,
        "stored_name": stored_name,
        "qr_name": qr_name,
        "qr_target_url": qr_target_url,
        "size_readable": f"{round(size / 1024, 2)} KB",
        "created_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "text_preview": text[:500],
    }
    add_item_record(item)
    return item


def list_item_responses(url_root):
    return [build_item_response(item, url_root) for item in load_items()]


def build_item_response(item, url_root):
    stored_name = ensure_prefixed_path(item["stored_name"], "files")
    qr_name = ensure_prefixed_path(item["qr_name"], "qr")
    text_preview = item.get("text_preview", "")
    if item.get("kind") == "text" and not text_preview:
        file_path = resolve_storage_path(stored_name)
        if file_path and os.path.isfile(file_path):
            text_preview = read_text_preview(file_path)

    qr_target_url = item.get("qr_target_url", "")
    text_link = normalize_text_link(text_preview) if item.get("kind") == "text" else ""
    if text_link and qr_target_url != text_link:
        qr_target_url = text_link
        item["qr_target_url"] = qr_target_url
        item["qr_name"] = save_qr_for_url(qr_target_url, prefix=(item.get("keyword") or "text"))
        qr_name = item["qr_name"]
        persist_item_update(item)

    return {
        "id": item["id"],
        "kind": item["kind"],
        "keyword": item.get("keyword", ""),
        "originalName": item["original_name"],
        "fileUrl": build_file_url(stored_name, url_root),
        "qrCodeUrl": build_file_url(qr_name, url_root),
        "qrTargetUrl": qr_target_url or build_file_url(stored_name, url_root),
        "sizeReadable": item["size_readable"],
        "createdAt": item["created_at"],
        "textPreview": text_preview,
    }


def persist_item_update(updated_item):
    items = load_items()
    for index, item in enumerate(items):
        if item.get("id") == updated_item.get("id"):
            items[index] = updated_item
            save_items(items)
            return


def delete_item(item_id):
    items = load_items()
    target = None
    remaining = []

    for item in items:
        if item.get("id") == item_id and target is None:
            target = item
        else:
            remaining.append(item)

    if target is None:
        return False

    delete_item_files(target)
    save_items(remaining)
    return True


def read_text_preview(file_path):
    try:
        with open(file_path, "r", encoding="utf-8", errors="ignore") as text_file:
            return text_file.read(500)
    except OSError:
        return ""
