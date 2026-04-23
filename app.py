from flask import Flask, request, jsonify, send_from_directory, render_template_string
import base64
import collections
from datetime import datetime
import io
import ipaddress
import json
import mimetypes
import os
import shutil
from urllib.parse import quote
from qrcode.main import QRCode
import re
import socket
import sys
import uuid

SIGNALS = collections.defaultdict(list)


def gen_id():
    return uuid.uuid4().hex[:8]


def resolve_storage_root():
    manual_root = os.getenv("APP_STORAGE_DIR", "").strip()
    if manual_root:
        return manual_root

    if getattr(sys, "frozen", False):
        # Packaged apps should write to user-writable locations.
        if sys.platform == "darwin":
            return os.path.expanduser("~/Library/Application Support/局域网互传")
        if os.name == "nt":
            base = os.getenv("LOCALAPPDATA", os.path.expanduser("~"))
            return os.path.join(base, "局域网互传")
        return os.path.join(os.path.expanduser("~"), ".local", "share", "局域网互传")

    return "storage"


STORAGE_ROOT = resolve_storage_root()
LEGACY_UPLOAD_FOLDER = "uploads" if not getattr(sys, "frozen", False) else os.path.join(STORAGE_ROOT, "uploads-legacy")
FILES_FOLDER = os.path.join(STORAGE_ROOT, "files")
QR_FOLDER = os.path.join(STORAGE_ROOT, "qr")
INDEX_FILE = os.path.join(STORAGE_ROOT, "index.json")

app = Flask(__name__)
app.config["FILES_FOLDER"] = FILES_FOLDER
app.config["QR_FOLDER"] = QR_FOLDER
# 返回的 JSON 里直接输出中文，避免 fileUrl 被显示成 \uXXXX 后误复制
app.config["JSON_AS_ASCII"] = False


def ensure_storage_layout():
    os.makedirs(app.config["FILES_FOLDER"], exist_ok=True)
    os.makedirs(app.config["QR_FOLDER"], exist_ok=True)
    os.makedirs(LEGACY_UPLOAD_FOLDER, exist_ok=True)
    if not os.path.exists(INDEX_FILE):
        legacy_index = os.path.join(LEGACY_UPLOAD_FOLDER, "index.json")
        if os.path.exists(legacy_index):
            shutil.copy2(legacy_index, INDEX_FILE)
        else:
            with open(INDEX_FILE, "w", encoding="utf-8") as file:
                json.dump([], file, ensure_ascii=False)


def secure_unicode_filename(filename):
    return re.sub(r"[^a-zA-Z0-9\u4e00-\u9fa5._-]", "", filename)


def load_items():
    try:
        with open(INDEX_FILE, "r", encoding="utf-8") as file:
            data = json.load(file)
            if isinstance(data, list):
                return data
    except (FileNotFoundError, json.JSONDecodeError):
        pass
    return []


def save_items(items):
    with open(INDEX_FILE, "w", encoding="utf-8") as file:
        json.dump(items, file, ensure_ascii=False, indent=2)


def normalize_storage_name(value):
    return (value or "").replace("\\", "/").lstrip("/")


def ensure_prefixed_path(filename, folder):
    normalized = normalize_storage_name(filename)
    if normalized.startswith("files/") or normalized.startswith("qr/"):
        return normalized
    return f"{folder}/{normalized}" if normalized else normalized


def resolve_storage_path(prefixed_name):
    normalized = normalize_storage_name(prefixed_name)
    if not normalized:
        return ""
    if normalized.startswith("files/"):
        return os.path.join(STORAGE_ROOT, normalized)
    if normalized.startswith("qr/"):
        return os.path.join(STORAGE_ROOT, normalized)
    return os.path.join(LEGACY_UPLOAD_FOLDER, normalized)


def build_file_url(filename):
    """
    生成分发用的绝对 URL。路径中含中文/空格等时，对每段做百分号编码，
    这样复制链接或扫码在 Windows / mac / 手机浏览器中行为一致。
    """
    normalized = normalize_storage_name(filename)
    if not normalized:
        return f"{request.url_root}uploads/"
    segments = [s for s in normalized.split("/") if s]
    path_safe = "/".join(quote(seg, safe="") for seg in segments)
    return f"{request.url_root}uploads/{path_safe}"


def build_qr_image(url):
    qr = QRCode()
    qr.add_data(url)
    qr.make(fit=True)
    img = qr.make_image()
    return img


def save_qr_for_url(url, prefix="qr"):
    img = build_qr_image(url)
    qr_filename = f"{prefix}-{gen_id()}.png"
    qr_path = os.path.join(app.config["QR_FOLDER"], qr_filename)
    img.save(qr_path)
    return f"qr/{qr_filename}"


def build_qr_data_url(url):
    img = build_qr_image(url)
    buffer = io.BytesIO()
    img.save(buffer, format="PNG")
    return "data:image/png;base64," + base64.b64encode(buffer.getvalue()).decode("ascii")


def guess_lan_ip():
    # Optional manual override, useful when host has multiple adapters/VPN.
    manual_ip = os.getenv("APP_LAN_IP", "").strip()
    if manual_ip:
        return manual_ip

    def is_good_lan_ip(ip_text):
        try:
            ip_obj = ipaddress.ip_address(ip_text)
        except ValueError:
            return False
        if ip_obj.is_loopback or ip_obj.is_link_local:
            return False
        # Exclude benchmarking / virtual network range often seen on VPN adapters.
        if ip_obj in ipaddress.ip_network("198.18.0.0/15"):
            return False
        return ip_obj.is_private

    # Preferred route-derived address.
    try:
        sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        sock.connect(("8.8.8.8", 80))
        ip = sock.getsockname()[0]
        sock.close()
        if is_good_lan_ip(ip):
            return ip
    except OSError:
        pass

    # Fallback: enumerate local IPv4 candidates.
    candidates = set()
    try:
        for info in socket.getaddrinfo(socket.gethostname(), None, socket.AF_INET, socket.SOCK_DGRAM):
            candidates.add(info[4][0])
    except OSError:
        pass

    for ip in sorted(candidates):
        if is_good_lan_ip(ip):
            return ip

    return "127.0.0.1"


def detect_item_kind(filename, mime_type):
    if mime_type and mime_type.startswith("image/"):
        return "image"
    ext = os.path.splitext(filename)[1].lower()
    if ext in [".txt", ".md", ".json", ".log", ".csv"]:
        return "text"
    return "file"


def add_item_record(item):
    items = load_items()
    items.insert(0, item)
    save_items(items)


def create_item_from_uploaded_file(uploaded_file, keyword):
    safe_name = secure_unicode_filename(uploaded_file.filename) or f"file-{gen_id()}"
    stored_name = f"{keyword + '-' if keyword else ''}{gen_id()}-{safe_name}"
    file_path = os.path.join(app.config["FILES_FOLDER"], stored_name)
    uploaded_file.save(file_path)

    mime_type, _ = mimetypes.guess_type(stored_name)
    kind = detect_item_kind(stored_name, mime_type)
    size = os.path.getsize(file_path)
    size_readable = f"{round(size / 1024, 2)} KB"
    file_storage_name = f"files/{stored_name}"
    file_url = build_file_url(file_storage_name)
    qr_name = save_qr_for_url(file_url, prefix=(keyword or "file"))

    text_preview = ""
    if kind == "text":
        try:
            with open(file_path, "r", encoding="utf-8", errors="ignore") as text_file:
                text_preview = text_file.read(500)
        except OSError:
            text_preview = ""

    item = {
        "id": gen_id(),
        "kind": kind,
        "keyword": keyword,
        "original_name": safe_name,
        "stored_name": file_storage_name,
        "qr_name": qr_name,
        "size_readable": size_readable,
        "created_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "text_preview": text_preview,
    }
    add_item_record(item)
    return item


@app.route("/api/config")
def get_config():
    current_host = request.host.split(":")[0]
    current_port = request.environ.get("SERVER_PORT", "5001")
    lan_ip = guess_lan_ip()
    lan_url = f"http://{lan_ip}:{current_port}/"
    if current_host not in ["127.0.0.1", "localhost"]:
        lan_url = request.url_root
    entry_qr_data_url = build_qr_data_url(lan_url)
    return jsonify({"lanUrl": lan_url, "entryQrDataUrl": entry_qr_data_url})


def get_resource_path(relative_path):
    """ 获取资源绝对路径，兼容开发环境和各种打包环境 """
    candidates = []
    
    # 1. 基础路径
    if hasattr(sys, '_MEIPASS'):
        # PyInstaller 临时目录
        candidates.append(os.path.join(sys._MEIPASS, relative_path))
        # 往上一级找（应对 Mac Frameworks 目录结构）
        candidates.append(os.path.join(sys._MEIPASS, "..", "Resources", relative_path))
    
    # 2. 基于可执行文件的相对路径
    exe_dir = os.path.dirname(sys.executable)
    candidates.append(os.path.join(exe_dir, relative_path))
    candidates.append(os.path.join(exe_dir, "..", "Resources", relative_path))
    
    # 3. 开发环境路径
    base_path = os.path.dirname(os.path.abspath(__file__))
    candidates.append(os.path.join(base_path, relative_path))
    
    # 尝试返回第一个存在的 index.html 所在的父目录
    for p in candidates:
        if os.path.exists(os.path.join(p, "index.html")):
            return p
            
    # 如果都没找到 index.html，就返回第一个
    return candidates[0]


@app.route("/")
def index():
    # 尝试在根目录找（打包环境）或者在 frontend/dist 找（开发环境）
    dist_dir = get_resource_path("frontend/dist")
    # 如果没找到 frontend/dist，尝试直接看当前目录（因为我们刚才在 spec 里平铺了）
    if not os.path.exists(os.path.join(dist_dir, "index.html")):
        dist_dir = get_resource_path(".")

    index_path = os.path.join(dist_dir, "index.html")
    if os.path.exists(index_path):
        return send_from_directory(dist_dir, "index.html")
    
    return f"Frontend not built or path error.<br>Searched at: {index_path}"


@app.route("/assets/<path:path>")
def send_assets(path):
    # 打包后 assets 通常在根目录的 assets 下
    dist_dir = get_resource_path("assets")
    # 如果不存在，尝试在 frontend/dist/assets 下找（开发环境）
    if not os.path.exists(dist_dir):
        dist_dir = get_resource_path("frontend/dist/assets")
        
    return send_from_directory(dist_dir, path)
def build_item_response(item):
    stored_name = ensure_prefixed_path(item["stored_name"], "files")
    qr_name = ensure_prefixed_path(item["qr_name"], "qr")
    text_preview = item.get("text_preview", "")
    if item.get("kind") == "text" and not text_preview:
        file_path = resolve_storage_path(stored_name)
        if file_path and os.path.isfile(file_path):
            try:
                with open(file_path, "r", encoding="utf-8", errors="ignore") as text_file:
                    text_preview = text_file.read(500)
            except OSError:
                text_preview = ""
    return {
        "id": item["id"],
        "kind": item["kind"],
        "keyword": item.get("keyword", ""),
        "originalName": item["original_name"],
        "fileUrl": build_file_url(stored_name),
        "qrCodeUrl": build_file_url(qr_name),
        "sizeReadable": item["size_readable"],
        "createdAt": item["created_at"],
        "textPreview": text_preview,
    }


@app.route("/api/rtc/signal/<target_id>", methods=["GET", "POST"])
def rtc_signal(target_id):
    if request.method == "POST":
        data = request.get_json(silent=True) or {}
        SIGNALS[target_id].append(data)
        # 限制存储量
        if len(SIGNALS[target_id]) > 20:
            SIGNALS[target_id].pop(0)
        return jsonify({"ok": True})
    else:
        signals = SIGNALS.pop(target_id, [])
        return jsonify({"signals": signals})


@app.route("/api/items", methods=["GET"])
def get_items():
    items = load_items()
    return jsonify({"items": [build_item_response(item) for item in items]})


@app.route("/api/items/<item_id>", methods=["DELETE"])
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
        return jsonify({"error": "Item not found"}), 404

    for key in ["stored_name", "qr_name"]:
        file_path = resolve_storage_path(target.get(key, ""))
        if file_path and os.path.isfile(file_path):
            try:
                os.remove(file_path)
            except OSError:
                pass

    save_items(remaining)
    return jsonify({"ok": True, "id": item_id})


@app.route("/upload", methods=["POST"])
def upload_file():
    files = request.files.getlist("files")
    if not files and "file" in request.files:
        files = [request.files["file"]]
    files = [single_file for single_file in files if single_file and single_file.filename]
    keyword = secure_unicode_filename(request.form.get("keyword", "").strip())
    if not files:
        return jsonify({"error": "No selected files"}), 400

    created_items = [create_item_from_uploaded_file(single_file, keyword) for single_file in files]
    first_item = created_items[0]

    return jsonify(
        {
            "count": len(created_items),
            "fileUrl": build_file_url(first_item["stored_name"]),
            "qrCodeUrl": build_file_url(first_item["qr_name"]),
            "item": build_item_response(first_item),
            "items": [build_item_response(item) for item in created_items],
        }
    )


@app.route("/generate_text_qr", methods=["POST"])
def generate_text_qr():
    data = request.get_json(silent=True) or {}
    text = data.get("text", "").strip()
    keyword = secure_unicode_filename(data.get("keyword", "").strip())
    if not text:
        return jsonify({"error": "No text provided"}), 400

    safe_prefix = keyword if keyword else "text"
    text_name = f"{safe_prefix}-{gen_id()}.txt"
    text_path = os.path.join(app.config["FILES_FOLDER"], text_name)
    with open(text_path, "w", encoding="utf-8") as text_file:
        text_file.write(text)

    stored_name = f"files/{text_name}"
    text_url = build_file_url(stored_name)
    qr_name = save_qr_for_url(text_url, prefix=safe_prefix)
    size = os.path.getsize(text_path)

    item = {
        "id": gen_id(),
        "kind": "text",
        "keyword": keyword,
        "original_name": text_name,
        "stored_name": stored_name,
        "qr_name": qr_name,
        "size_readable": f"{round(size / 1024, 2)} KB",
        "created_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "text_preview": text[:500],
    }
    add_item_record(item)

    return jsonify(
        {
            "textUrl": text_url,
            "qrCodeUrl": build_file_url(qr_name),
            "item": build_item_response(item),
        }
    )


@app.route("/uploads/<path:filename>")
def uploaded_file(filename):
    normalized = normalize_storage_name(filename)
    if normalized.startswith("files/"):
        return send_from_directory(app.config["FILES_FOLDER"], normalized[len("files/") :], as_attachment=False)
    if normalized.startswith("qr/"):
        return send_from_directory(app.config["QR_FOLDER"], normalized[len("qr/") :], as_attachment=False)

    # 兼容旧链接：仍从历史 uploads 目录读取
    return send_from_directory(LEGACY_UPLOAD_FOLDER, normalized, as_attachment=False)


def migrate_existing_storage():
    items = load_items()
    changed = False

    for item in items:
        stored_name = normalize_storage_name(item.get("stored_name", ""))
        if stored_name and not stored_name.startswith("files/"):
            source = os.path.join(LEGACY_UPLOAD_FOLDER, stored_name)
            dest_name = os.path.basename(stored_name)
            dest = os.path.join(app.config["FILES_FOLDER"], dest_name)
            if os.path.exists(source) and not os.path.exists(dest):
                shutil.move(source, dest)
            item["stored_name"] = f"files/{dest_name}"
            changed = True

        qr_name = normalize_storage_name(item.get("qr_name", ""))
        if qr_name and not qr_name.startswith("qr/"):
            source = os.path.join(LEGACY_UPLOAD_FOLDER, qr_name)
            dest_name = os.path.basename(qr_name)
            dest = os.path.join(app.config["QR_FOLDER"], dest_name)
            if os.path.exists(source) and not os.path.exists(dest):
                shutil.move(source, dest)
            item["qr_name"] = f"qr/{dest_name}"
            changed = True

    if changed:
        save_items(items)


ensure_storage_layout()
migrate_existing_storage()


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5001, debug=True)