import json
import os
import re
import shutil

from .config import PATHS


def ensure_storage_layout():
    os.makedirs(PATHS.files_folder, exist_ok=True)
    os.makedirs(PATHS.qr_folder, exist_ok=True)
    os.makedirs(PATHS.legacy_upload_folder, exist_ok=True)

    if os.path.exists(PATHS.index_file):
        return

    legacy_index = os.path.join(PATHS.legacy_upload_folder, "index.json")
    if os.path.exists(legacy_index):
        shutil.copy2(legacy_index, PATHS.index_file)
        return

    with open(PATHS.index_file, "w", encoding="utf-8") as file:
        json.dump([], file, ensure_ascii=False)


def secure_unicode_filename(filename):
    return re.sub(r"[^a-zA-Z0-9\u4e00-\u9fa5._-]", "", filename or "")


def load_items():
    try:
        with open(PATHS.index_file, "r", encoding="utf-8") as file:
            data = json.load(file)
            if isinstance(data, list):
                return data
    except (FileNotFoundError, json.JSONDecodeError):
        pass
    return []


def save_items(items):
    with open(PATHS.index_file, "w", encoding="utf-8") as file:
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
        return os.path.join(PATHS.storage_root, normalized)
    if normalized.startswith("qr/"):
        return os.path.join(PATHS.storage_root, normalized)
    return os.path.join(PATHS.legacy_upload_folder, normalized)


def add_item_record(item):
    items = load_items()
    items.insert(0, item)
    save_items(items)


def delete_item_files(item):
    for key in ["stored_name", "qr_name"]:
        file_path = resolve_storage_path(item.get(key, ""))
        if file_path and os.path.isfile(file_path):
            try:
                os.remove(file_path)
            except OSError:
                pass


def migrate_existing_storage():
    items = load_items()
    changed = False

    for item in items:
        stored_name = normalize_storage_name(item.get("stored_name", ""))
        if stored_name and not stored_name.startswith("files/"):
            source = os.path.join(PATHS.legacy_upload_folder, stored_name)
            dest_name = os.path.basename(stored_name)
            dest = os.path.join(PATHS.files_folder, dest_name)
            if os.path.exists(source) and not os.path.exists(dest):
                shutil.move(source, dest)
            item["stored_name"] = f"files/{dest_name}"
            changed = True

        qr_name = normalize_storage_name(item.get("qr_name", ""))
        if qr_name and not qr_name.startswith("qr/"):
            source = os.path.join(PATHS.legacy_upload_folder, qr_name)
            dest_name = os.path.basename(qr_name)
            dest = os.path.join(PATHS.qr_folder, dest_name)
            if os.path.exists(source) and not os.path.exists(dest):
                shutil.move(source, dest)
            item["qr_name"] = f"qr/{dest_name}"
            changed = True

    if changed:
        save_items(items)
