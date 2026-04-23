from flask import Flask, request, jsonify, send_from_directory, render_template_string
import base64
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
    qr_filename = f"{prefix}-{uuid.uuid4()}.png"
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
    safe_name = secure_unicode_filename(uploaded_file.filename) or f"file-{uuid.uuid4()}"
    stored_name = f"{keyword + '-' if keyword else ''}{uuid.uuid4()}-{safe_name}"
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
        "id": str(uuid.uuid4()),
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


@app.route("/")
def index():
    current_host = request.host.split(":")[0]
    current_port = request.environ.get("SERVER_PORT", "5001")
    lan_ip = guess_lan_ip()
    lan_url = f"http://{lan_ip}:{current_port}/"
    if current_host not in ["127.0.0.1", "localhost"]:
        lan_url = request.url_root
    entry_qr_data_url = build_qr_data_url(lan_url)

    return render_template_string(
        """
<!DOCTYPE html>
<html lang="zh-CN">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>局域网互传助手</title>
  <style>
    :root { --bg:#f3f6fb; --card:#ffffff; --text:#0f172a; --muted:#64748b; --line:#dbe3ef; --primary:#2563eb; --ok:#059669; --err:#b91c1c; }
    * { box-sizing: border-box; }
    body { margin: 0; font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif; background: var(--bg); color: var(--text); }
    .container { max-width: 1180px; margin: 0 auto; padding: 16px; }
    .card { background: var(--card); border: 1px solid var(--line); border-radius: 14px; padding: 14px; margin-bottom: 14px; }
    .hero { display:flex; justify-content:space-between; gap:16px; align-items:center; flex-wrap:wrap; }
    .hero h1 { margin:0 0 6px; font-size:24px; }
    .muted { color: var(--muted); font-size: 13px; }
    .hero-qr { display:flex; gap:12px; align-items:center; }
    .qr { width: 106px; height: 106px; border-radius: 10px; border: 1px solid var(--line); }
    .layout { display:grid; grid-template-columns: 1.2fr 2fr; gap:14px; align-items:start; }
    .left { position: sticky; top: 10px; }
    .section-title { margin: 0 0 10px; font-size: 17px; }
    .field { margin-bottom: 8px; }
    input, textarea, button { width:100%; border-radius:10px; border:1px solid #cdd8e8; padding:10px; font-size:14px; }
    textarea { resize: vertical; min-height: 90px; }
    button { border:none; background: var(--primary); color:#fff; font-weight:600; cursor:pointer; }
    button:hover { filter: brightness(0.96); }
    .file-picker input[type="file"] { display:none; }
    .file-picker-btn { width:100%; display:flex; flex-direction:column; align-items:center; justify-content:center; gap:4px; border:2px dashed #9fb6d8; border-radius:12px; padding:14px 12px; background:#f8fbff; color:#1e3a5f; cursor:pointer; transition:all .18s ease; }
    .file-picker-btn:hover { border-color:#6f97cb; background:#f1f7ff; }
    .file-picker-btn:active { transform:translateY(1px); }
    .file-picker-icon { font-size:20px; line-height:1; }
    .file-picker-title { font-size:14px; font-weight:700; }
    .file-picker-sub { font-size:12px; color:#4b6b95; }
    .file-picker-text { margin-top:6px; font-size:12px; color:var(--muted); word-break:break-all; }
    .toolbar { display:flex; gap:8px; flex-wrap:wrap; margin-bottom:8px; background:#f1f5fb; border:1px solid #d9e3f1; padding:6px; border-radius:12px; }
    .chip { width:auto; min-width:68px; min-height:36px; padding:8px 14px; border:1px solid #cdd8e8; border-radius:10px; background:#fff; color:#334155; font-size:13px; font-weight:600; cursor:pointer; user-select:none; transition:all .16s ease; }
    .chip:hover { border-color:#9bb2d3; background:#f8fbff; }
    .chip:active { transform:translateY(1px); }
    .chip.active { background: var(--primary); color:#fff; border-color:var(--primary); box-shadow:0 2px 8px rgba(37,99,235,.28); }
    .records-head { display:flex; gap:8px; flex-wrap:wrap; align-items:center; justify-content:space-between; margin-bottom:8px; }
    .search { min-width: 220px; }
    .stats { font-size:12px; color:var(--muted); }
    .grid { display:grid; gap:10px; grid-template-columns: repeat(auto-fill, minmax(260px, 1fr)); }
    .item { border:1px solid var(--line); border-radius:12px; padding:10px; }
    .item-top { display:flex; gap:6px; margin-bottom:5px; flex-wrap:wrap; }
    .badge { background:#eef3fb; color:#334155; padding:2px 8px; border-radius:999px; font-size:11px; }
    .name { font-size:14px; font-weight:600; margin-bottom:4px; word-break:break-all; }
    .meta { color:var(--muted); font-size:12px; margin-bottom:8px; }
    .preview-wrap { position: relative; cursor: zoom-in; }
    .preview-img { width:100%; max-height:190px; object-fit:contain; border-radius:8px; background:#f8fafc; border:1px solid #eff4fa; display:block; }
    .preview-icon { position:absolute; right:8px; bottom:8px; width:28px; height:28px; border-radius:50%; background:rgba(15,23,42,.66); color:#fff; display:flex; align-items:center; justify-content:center; font-size:14px; }
    pre { margin:0; padding:8px; border-radius:8px; background:#f8fafc; border:1px solid #eff4fa; max-height:140px; overflow:auto; white-space:pre-wrap; word-break:break-word; font-size:12px; }
    .links { margin-top:8px; display:flex; gap:12px; font-size:13px; align-items:center; flex-wrap:wrap; }
    .links a { color: var(--primary); text-decoration:none; cursor:pointer; }
    .link-btn { border:none; background:transparent; color:#dc2626; font-size:13px; padding:0; cursor:pointer; width:auto; }
    .link-btn:hover { text-decoration:underline; }
    .progress-wrap { margin-top: 6px; }
    .progress-bar { height:10px; border-radius:999px; background:#e7edf7; overflow:hidden; }
    .progress-fill { height:100%; width:0%; background:var(--primary); transition: width .2s; }
    .upload-detail { font-size: 12px; margin-top: 4px; }
    .upload-detail.ok { color: var(--ok); }
    .upload-detail.err { color: var(--err); }
    .empty { text-align:center; color:var(--muted); padding:24px 0; border:1px dashed var(--line); border-radius:12px; background:#fafcff; }
    .img-modal { position:fixed; inset:0; background:rgba(2,8,23,.78); display:none; align-items:center; justify-content:center; z-index:9999; padding:20px; }
    .img-modal.open { display:flex; }
    .img-modal-content { max-width:min(96vw,1200px); max-height:90vh; border-radius:12px; background:#0b1220; padding:10px; }
    .img-modal-content img { max-width:100%; max-height:calc(90vh - 20px); display:block; border-radius:8px; }
    .img-modal-close { position:absolute; right:18px; top:14px; border:none; background:rgba(255,255,255,.2); color:#fff; width:36px; height:36px; border-radius:50%; font-size:18px; line-height:1; cursor:pointer; }

    /* Custom Modal */
    .modal-overlay { position:fixed; inset:0; background:rgba(15,23,42,0.4); backdrop-filter:blur(4px); display:none; align-items:center; justify-content:center; z-index:10000; padding:20px; animation: fadeIn 0.2s ease; }
    .modal-overlay.open { display:flex; }
    .modal-box { background:var(--card); border:1px solid var(--line); border-radius:18px; width:100%; max-width:380px; padding:24px; box-shadow:0 20px 25px -5px rgba(0,0,0,0.1), 0 8px 10px -6px rgba(0,0,0,0.1); transform:scale(0.95); transition:transform 0.2s cubic-bezier(0.34, 1.56, 0.64, 1); }
    .modal-overlay.open .modal-box { transform:scale(1); }
    .modal-title { font-size:18px; font-weight:700; margin-bottom:12px; color:var(--text); }
    .modal-body { font-size:14px; color:var(--muted); line-height:1.6; margin-bottom:24px; }
    .modal-footer { display:flex; gap:12px; justify-content:flex-end; }
    .modal-btn { width:auto; min-width:85px; padding:10px 18px; border-radius:10px; font-size:14px; font-weight:600; cursor:pointer; transition:all 0.15s; border:none; }
    .modal-btn-cancel { background:#f1f5fb; color:#475569; border:1px solid var(--line); }
    .modal-btn-cancel:hover { background:#e2e8f0; }
    .modal-btn-confirm { background:var(--primary); color:#fff; }
    .modal-btn-confirm:hover { filter:brightness(1.05); box-shadow:0 4px 12px rgba(37,99,235,0.2); }
    .modal-btn-confirm:active { transform:translateY(1px); }

    /* Toast Notification */
    #toastContainer { position:fixed; top:20px; left:50%; transform:translateX(-50%); z-index:11000; display:flex; flex-direction:column; gap:10px; pointer-events:none; }
    .toast { pointer-events:auto; background:#fff; border:1px solid var(--line); border-radius:12px; padding:12px 20px; box-shadow:0 10px 15px -3px rgba(0,0,0,0.1); display:flex; align-items:center; gap:10px; min-width:200px; animation: slideInUp 0.3s ease; }
    .toast.err { border-left:4px solid var(--err); }
    .toast.ok { border-left:4px solid var(--ok); }
    .toast-text { font-size:14px; font-weight:500; }

    @keyframes fadeIn { from { opacity:0; } to { opacity:1; } }
    @keyframes slideInUp { from { transform:translateY(-20px); opacity:0; } to { transform:translateY(0); opacity:1; } }
    @media (max-width: 920px) {
      .layout { grid-template-columns: 1fr; }
      .left { position: static; }
      .hero { align-items:flex-start; }
      .hero-qr { width:100%; }
      .search { width:100%; min-width: 0; }
    }
  </style>
</head>
<body>
  <div class="container">
    <div class="card hero">
      <div>
        <h1>局域网互传</h1>
        <div class="muted">同一页面支持手机/电脑互传文件、图片、文字并实时预览。</div>
      </div>
      <div class="hero-qr">
        <img class="qr" src="{{ entry_qr_data_url }}" alt="入口二维码" />
        <div>
          <div class="muted">手机扫码打开</div>
          <div><a href="{{ lan_url }}" target="_blank">{{ lan_url }}</a></div>
        </div>
      </div>
    </div>

    <div class="layout">
      <div class="left">
        <div class="card">
          <h2 class="section-title">批量上传</h2>
          <div class="muted">支持手机和电脑一次多选上传。</div>
          <form id="uploadForm">
            <div class="field file-picker">
              <label for="fileInput" class="file-picker-btn">
                <span class="file-picker-icon">📁</span>
                <span class="file-picker-title">点击选择文件</span>
                <span class="file-picker-sub">支持多选（图片/文档/其他文件）</span>
              </label>
              <input type="file" id="fileInput" name="files" multiple required />
              <div id="filePickerText" class="file-picker-text">尚未选择文件</div>
            </div>
            <div class="field"><input type="text" id="keywordInput" name="keyword" placeholder="标签（可选）" /></div>
            <button type="submit">开始上传</button>
          </form>
          <div class="progress-wrap">
            <div class="progress-bar"><div id="uploadProgressFill" class="progress-fill"></div></div>
            <div id="uploadProgressText" class="muted">等待上传</div>
          </div>
          <div id="uploadResult" class="muted"></div>
          <div id="uploadDetails"></div>
        </div>

        <div class="card">
          <h2 class="section-title">发送文字</h2>
          <form id="textForm">
            <div class="field"><textarea id="textInput" placeholder="输入要互传的文字" required></textarea></div>
            <div class="field"><input type="text" id="textKeywordInput" placeholder="标签（可选）" /></div>
            <button type="submit">发送文字</button>
          </form>
          <div id="textResult" class="muted"></div>
        </div>
      </div>

      <div class="card">
        <div class="records-head">
          <h2 class="section-title" style="margin:0;">传输记录</h2>
          <input class="search" type="text" id="searchInput" placeholder="搜索文件名或标签" />
        </div>
        <div class="toolbar">
          <button type="button" class="chip active" data-kind="all">全部</button>
          <button type="button" class="chip" data-kind="image">图片</button>
          <button type="button" class="chip" data-kind="file">文件</button>
          <button type="button" class="chip" data-kind="text">文字</button>
        </div>
        <div id="filterSummary" class="stats"></div>
        <div id="items" class="grid"></div>
      </div>
    </div>
  </div>
  <div id="imageModal" class="img-modal" aria-hidden="true">
    <button id="imageModalClose" class="img-modal-close" type="button" aria-label="关闭预览">×</button>
    <div class="img-modal-content">
      <img id="imageModalImg" src="" alt="图片预览" />
    </div>
  </div>

  <div id="confirmModal" class="modal-overlay">
    <div class="modal-box">
      <div id="confirmTitle" class="modal-title">确认操作</div>
      <div id="confirmBody" class="modal-body">确定要执行此操作吗？</div>
      <div class="modal-footer">
        <button type="button" id="confirmBtnCancel" class="modal-btn modal-btn-cancel">取消</button>
        <button type="button" id="confirmBtnOk" class="modal-btn modal-btn-confirm">确定</button>
      </div>
    </div>
  </div>

  <div id="toastContainer"></div>

  <script>
    let allItems = [];
    let activeKind = 'all';

    function escapeHtml(text) {
      return (text || '').replace(/&/g, '&amp;').replace(/</g, '&lt;');
    }

    function renderItems(items) {
      const root = document.getElementById('items');
      root.innerHTML = '';
      document.getElementById('filterSummary').textContent = `当前显示 ${items.length} 条记录`;
      if (!items.length) {
        root.innerHTML = '<div class="empty">暂无匹配记录，换个筛选试试。</div>';
        return;
      }
      items.forEach((item) => {
        const card = document.createElement('div');
        card.className = 'item';

        let preview = '';
        if (item.kind === 'image') {
          preview = `
            <div class="preview-wrap js-image-preview" data-src="${item.fileUrl}" title="点击预览大图">
              <img class="preview-img" src="${item.fileUrl}" alt="${item.originalName}" />
              <span class="preview-icon">🔍</span>
            </div>
          `;
        } else if (item.kind === 'text') {
          preview = `<pre>${escapeHtml(item.textPreview || '')}</pre>`;
        } else {
          preview = `<div class="muted">文件预览不可用</div>`;
        }

        card.innerHTML = `
          <div class="item-top">
            <span class="badge">${item.kind}</span>
            ${item.keyword ? `<span class="badge">${item.keyword}</span>` : ''}
          </div>
          <div class="name">${item.originalName}</div>
          <div class="meta">大小：${item.sizeReadable} | 时间：${item.createdAt}</div>
          <div>${preview}</div>
          <div class="links">
            <a href="${item.fileUrl}" target="_blank">打开/下载</a>
            <a href="${item.qrCodeUrl}" target="_blank">查看二维码</a>
            <button type="button" class="link-btn js-delete-item" data-id="${item.id}">删除</button>
          </div>
        `;
        root.appendChild(card);
      });
    }

    function applyFilters() {
      const keyword = document.getElementById('searchInput').value.trim().toLowerCase();
      const filtered = allItems.filter((item) => {
        const kindOk = activeKind === 'all' ? true : item.kind === activeKind;
        if (!kindOk) return false;
        if (!keyword) return true;
        const haystack = `${item.originalName} ${item.keyword || ''}`.toLowerCase();
        return haystack.includes(keyword);
      });
      renderItems(filtered);
    }

    async function fetchItems() {
      const res = await fetch('/api/items');
      const data = await res.json();
      allItems = data.items || [];
      applyFilters();
    }

    function formatMessage(containerId, text, isError = false) {
      const el = document.getElementById(containerId);
      el.style.color = isError ? '#b91c1c' : '#059669';
      el.textContent = text;
    }

    function setProgress(percent, text) {
      document.getElementById('uploadProgressFill').style.width = `${Math.max(0, Math.min(100, percent))}%`;
      document.getElementById('uploadProgressText').textContent = text;
    }

    function appendUploadDetail(text, ok = true) {
      const node = document.createElement('div');
      node.className = `upload-detail ${ok ? 'ok' : 'err'}`;
      node.textContent = text;
      document.getElementById('uploadDetails').appendChild(node);
    }

    function updateFilePickerText() {
      const fileInput = document.getElementById('fileInput');
      const textNode = document.getElementById('filePickerText');
      const files = Array.from(fileInput.files || []);
      if (!files.length) {
        textNode.textContent = '尚未选择文件';
        return;
      }
      if (files.length === 1) {
        textNode.textContent = `已选择 1 个文件：${files[0].name}`;
        return;
      }
      const names = files.slice(0, 3).map((file) => file.name).join('、');
      const suffix = files.length > 3 ? ` 等 ${files.length} 个文件` : '';
      textNode.textContent = `已选择 ${files.length} 个文件：${names}${suffix}`;
    }

    function uploadSingleFile(file, keyword, onProgress) {
      return new Promise((resolve, reject) => {
        const xhr = new XMLHttpRequest();
        xhr.open('POST', '/upload');

        xhr.upload.onprogress = (event) => {
          if (event.lengthComputable) {
            onProgress(event.loaded, event.total);
          }
        };

        xhr.onload = () => {
          let data = {};
          try {
            data = JSON.parse(xhr.responseText || '{}');
          } catch (e) {
            reject(new Error(`${file.name} 响应解析失败`));
            return;
          }
          if (xhr.status >= 200 && xhr.status < 300) {
            resolve(data);
          } else {
            reject(new Error(data.error || `${file.name} 上传失败`));
          }
        };

        xhr.onerror = () => reject(new Error(`${file.name} 网络错误`));

        const formData = new FormData();
        formData.append('files', file);
        formData.append('keyword', keyword);
        xhr.send(formData);
      });
    }

    document.getElementById('uploadForm').addEventListener('submit', async (e) => {
      e.preventDefault();
      const fileInput = document.getElementById('fileInput');
      if (!fileInput.files.length) return;
      document.getElementById('uploadDetails').innerHTML = '';

      const files = Array.from(fileInput.files);
      const keyword = document.getElementById('keywordInput').value.trim();
      let successCount = 0;
      let failCount = 0;
      let totalBytes = files.reduce((sum, file) => sum + (file.size || 0), 0);
      let completedBytes = 0;

      setProgress(0, `准备上传 ${files.length} 个文件...`);
      for (let index = 0; index < files.length; index += 1) {
        const file = files[index];
        let lastLoaded = 0;
        try {
          await uploadSingleFile(file, keyword, (loaded, total) => {
            const delta = Math.max(0, loaded - lastLoaded);
            lastLoaded = loaded;
            completedBytes += delta;
            const base = totalBytes > 0 ? totalBytes : total;
            const percent = base > 0 ? (completedBytes / base) * 100 : ((index + loaded / Math.max(1, total)) / files.length) * 100;
            setProgress(percent, `上传中：${index + 1}/${files.length} - ${file.name}`);
          });
          successCount += 1;
          appendUploadDetail(`成功：${file.name}`, true);
          setProgress(((index + 1) / files.length) * 100, `已完成：${index + 1}/${files.length}`);
        } catch (error) {
          failCount += 1;
          appendUploadDetail(`失败：${file.name} - ${error.message}`, false);
          setProgress(((index + 1) / files.length) * 100, `已完成：${index + 1}/${files.length}`);
        }
      }

      formatMessage(
        'uploadResult',
        `批量上传完成：成功 ${successCount}，失败 ${failCount}${failCount ? '（见下方明细）' : ''}`,
        failCount > 0
      );
      e.target.reset();
      updateFilePickerText();
      fetchItems();
    });

    document.getElementById('textForm').addEventListener('submit', async (e) => {
      e.preventDefault();
      const text = document.getElementById('textInput').value.trim();
      if (!text) return;

      const res = await fetch('/generate_text_qr', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          text,
          keyword: document.getElementById('textKeywordInput').value.trim()
        }),
      });
      const data = await res.json();
      if (!res.ok) {
        formatMessage('textResult', data.error || '发送失败', true);
        return;
      }
      formatMessage('textResult', '文字发送成功，已生成二维码。');
      e.target.reset();
      fetchItems();
    });

    document.querySelectorAll('.chip').forEach((button) => {
      button.addEventListener('click', () => {
        document.querySelectorAll('.chip').forEach((node) => node.classList.remove('active'));
        button.classList.add('active');
        activeKind = button.dataset.kind;
        applyFilters();
      });
    });
    document.getElementById('fileInput').addEventListener('change', updateFilePickerText);
    document.getElementById('searchInput').addEventListener('input', applyFilters);

    const imageModal = document.getElementById('imageModal');
    const imageModalImg = document.getElementById('imageModalImg');
    function openImageModal(src) {
      imageModalImg.src = src;
      imageModal.classList.add('open');
      imageModal.setAttribute('aria-hidden', 'false');
    }
    function closeImageModal() {
      imageModal.classList.remove('open');
      imageModal.setAttribute('aria-hidden', 'true');
      imageModalImg.src = '';
    }
    function showToast(msg, type = 'ok') {
      const container = document.getElementById('toastContainer');
      const el = document.createElement('div');
      el.className = `toast ${type}`;
      el.innerHTML = `<span class="toast-icon">${type === 'ok' ? '✅' : '❌'}</span><span class="toast-text">${msg}</span>`;
      container.appendChild(el);
      setTimeout(() => {
        el.style.opacity = '0';
        el.style.transform = 'translateY(-10px)';
        el.style.transition = 'all 0.3s ease';
        setTimeout(() => el.remove(), 300);
      }, 3000);
    }

    function customConfirm(title, message) {
      return new Promise((resolve) => {
        const modal = document.getElementById('confirmModal');
        document.getElementById('confirmTitle').textContent = title;
        document.getElementById('confirmBody').textContent = message;
        modal.classList.add('open');

        const cleanup = (result) => {
          modal.classList.remove('open');
          document.getElementById('confirmBtnOk').removeEventListener('click', onOk);
          document.getElementById('confirmBtnCancel').removeEventListener('click', onCancel);
          resolve(result);
        };
        const onOk = () => cleanup(true);
        const onCancel = () => cleanup(false);

        document.getElementById('confirmBtnOk').addEventListener('click', onOk);
        document.getElementById('confirmBtnCancel').addEventListener('click', onCancel);
      });
    }

    document.getElementById('items').addEventListener('click', async (event) => {
      const deleteBtn = event.target.closest('.js-delete-item');
      if (deleteBtn) {
        event.preventDefault();
        const itemId = deleteBtn.dataset.id;
        if (!itemId) return;
        
        const confirmed = await customConfirm('删除确认', '确定要删除这条历史记录吗？相关文件和二维码会一起删除。');
        if (!confirmed) return;

        try {
          const res = await fetch(`/api/items/${itemId}`, { method: 'DELETE' });
          const data = await res.json();
          if (!res.ok) {
            showToast(data.error || '删除失败', 'err');
            return;
          }
          showToast('已成功删除记录');
          await fetchItems();
        } catch (error) {
          showToast('删除失败，请稍后再试', 'err');
        }
        return;
      }

      const trigger = event.target.closest('.js-image-preview');
      if (!trigger) return;
      event.preventDefault();
      openImageModal(trigger.dataset.src);
    });
    document.getElementById('imageModalClose').addEventListener('click', closeImageModal);
    imageModal.addEventListener('click', (event) => {
      if (event.target === imageModal) closeImageModal();
    });
    document.addEventListener('keydown', (event) => {
      if (event.key === 'Escape' && imageModal.classList.contains('open')) closeImageModal();
    });

    fetchItems();
    updateFilePickerText();
    setInterval(fetchItems, 10000);
  </script>
</body>
</html>
        """,
        lan_url=lan_url,
        entry_qr_data_url=entry_qr_data_url,
    )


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
    text_name = f"{safe_prefix}-{uuid.uuid4()}.txt"
    text_path = os.path.join(app.config["FILES_FOLDER"], text_name)
    with open(text_path, "w", encoding="utf-8") as text_file:
        text_file.write(text)

    stored_name = f"files/{text_name}"
    text_url = build_file_url(stored_name)
    qr_name = save_qr_for_url(text_url, prefix=safe_prefix)
    size = os.path.getsize(text_path)

    item = {
        "id": str(uuid.uuid4()),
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