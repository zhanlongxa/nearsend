import os
import re
import uuid
import warnings
from datetime import datetime
from urllib.parse import quote, urlencode, urlsplit

from flask import current_app, request
from PIL import Image, UnidentifiedImageError
# Register the extra preview formats without loading every Pillow plugin on first upload.
from PIL import IcoImagePlugin, TiffImagePlugin, WebPImagePlugin  # noqa: F401

from ..config import get_paths
from ..security import download_token, pairing_url
from ..storage import add_item_records, delete_item_files, delete_item_record, load_items, normalize_storage_name
from .network import guess_lan_ip
from .qr import build_qr_data_url


TEXT_EXTENSIONS = {".txt", ".md", ".json", ".log", ".csv"}
RASTER_FORMATS = {"PNG": "image/png", "JPEG": "image/jpeg", "GIF": "image/gif", "WEBP": "image/webp", "BMP": "image/bmp", "TIFF": "image/tiff", "ICO": "image/x-icon"}


Image.preinit()
PREVIEW_FORMATS = tuple(fmt for fmt in RASTER_FORMATS if fmt in Image.OPEN)


def public_base_url():
    configured = current_app.config["PUBLIC_BASE_URL"]
    if configured:
        return configured.rstrip("/") + "/"
    parsed = urlsplit(request.url_root)
    host = parsed.hostname
    if os.getenv("APP_LAN_IP") or host in ("127.0.0.1", "localhost", "::1", "0.0.0.0"):
        host = guess_lan_ip()
        port = parsed.port or (443 if parsed.scheme == "https" else 80)
        return f"{parsed.scheme}://{host}:{port}/"
    return request.url_root


def build_file_url(filename, url_root):
    name = normalize_storage_name(filename)
    path = "/".join(quote(segment, safe="") for segment in name.split("/"))
    return f"{url_root}uploads/{path}?{urlencode({'share': download_token(name)})}"


def build_config_payload():
    base = public_base_url()
    entry = pairing_url(base)
    return {"lanUrl": entry, "baseUrl": base, "entryQrDataUrl": build_qr_data_url(entry)}


def normalize_text_link(text):
    value = text.strip()
    if value.lower().startswith("www."):
        value = "https://" + value
    if re.search(r"\s", value):
        return ""
    try:
        parsed = urlsplit(value)
        if parsed.scheme.lower() in ("http", "https") and parsed.hostname:
            return value
    except ValueError:
        pass
    return ""


def read_external_link(path):
    try:
        with open(path, encoding="utf-8", errors="strict") as file:
            text = file.read(current_app.config["MAX_TEXT_LENGTH"] + 1)
        if len(text) <= current_app.config["MAX_TEXT_LENGTH"]:
            return normalize_text_link(text)
    except (OSError, UnicodeError):
        pass
    return ""


def inspect_file(path, original_name):
    # Neither the extension nor the multipart Content-Type establishes safety.
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("error", Image.DecompressionBombWarning)
            with Image.open(path, formats=PREVIEW_FORMATS) as image:
                mime_type = RASTER_FORMATS.get(image.format)
                image.verify()
                if mime_type:
                    return "image", mime_type
    except (OSError, ValueError, UnidentifiedImageError, Image.DecompressionBombError, Image.DecompressionBombWarning):
        pass
    if os.path.splitext(original_name)[1].lower() in TEXT_EXTENSIONS:
        return "text", "text/plain"
    return "file", "application/octet-stream"


def _record(path, original_name, keyword, item_id):
    kind, mime = inspect_file(path, original_name)
    size = os.path.getsize(path)
    return {
        "id": item_id, "kind": kind, "mime_type": mime, "keyword": keyword,
        "original_name": original_name, "stored_name": "files/" + os.path.basename(path),
        "size_bytes": size, "size_readable": f"{round(size / 1024, 2)} KB",
        "created_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "text_preview": read_text_preview(path) if kind == "text" else "",
        "external_url": read_external_link(path) if kind == "text" else "",
    }


def create_uploaded_items(files, keyword):
    pending, paths = [], []
    try:
        for uploaded in files:
            item_id = str(uuid.uuid4())
            original_name = uploaded.filename.replace("\\", "/").rsplit("/", 1)[-1]
            path = os.path.join(get_paths().files_folder, item_id)
            paths.append(path)
            uploaded.save(path, buffer_size=256 * 1024)
            pending.append(_record(path, original_name, keyword, item_id))
        add_item_records(pending)
        return pending
    except Exception:
        for path in paths:
            try:
                os.remove(path)
            except FileNotFoundError:
                pass
        raise


def create_text_item(text, keyword):
    item_id = str(uuid.uuid4())
    path = os.path.join(get_paths().files_folder, item_id)
    try:
        with open(path, "w", encoding="utf-8") as file:
            file.write(text)
        item = _record(path, f"text-{item_id}.txt", keyword, item_id)
        add_item_records([item])
        return item
    except Exception:
        try:
            os.remove(path)
        except FileNotFoundError:
            pass
        raise


def list_item_responses(url_root):
    return [build_item_response(item, url_root) for item in load_items()]


def qr_target(item, url_root):
    # Link oversized URLs to their full text file instead of truncating them.
    external = item.get("external_url", "")
    if external and len(external.encode("utf-8")) <= 1800:
        return external
    return build_file_url(item["stored_name"], url_root)


def build_item_response(item, url_root):
    return {
        "id": item["id"], "kind": item["kind"], "keyword": item.get("keyword", ""),
        "previewUrl": f"{request.url_root}uploads/{quote(item['stored_name'], safe='/')}",
        "originalName": item["original_name"], "fileUrl": build_file_url(item["stored_name"], request.url_root),
        "qrCodeUrl": f"{request.url_root}api/items/{quote(item['id'], safe='')}/qr",
        "qrTargetUrl": qr_target(item, url_root),
        "isExternalLink": bool(item.get("external_url")) and len(item["external_url"].encode("utf-8")) <= 1800,
        "sizeReadable": item["size_readable"], "createdAt": item["created_at"],
        "textPreview": item.get("text_preview", ""),
    }


def delete_item(item_id):
    target = delete_item_record(item_id)
    if target is None:
        return False
    delete_item_files(target)
    return True


def read_text_preview(path):
    try:
        with open(path, encoding="utf-8", errors="replace") as file:
            return file.read(500)
    except OSError:
        return ""
