import json
import logging
import os
import shutil
import sqlite3
from contextlib import contextmanager

from flask import current_app
from werkzeug.exceptions import RequestEntityTooLarge

from .config import get_paths


@contextmanager
def connection(write=False):
    database = sqlite3.connect(get_paths().database_file, timeout=30)
    try:
        if write:
            database.execute("BEGIN IMMEDIATE")
        yield database
        database.commit()
    except Exception:
        database.rollback()
        raise
    finally:
        database.close()


def ensure_storage_layout():
    paths = get_paths()
    os.makedirs(paths.storage_root, mode=0o700, exist_ok=True)
    for directory in (paths.files_folder, paths.qr_folder, paths.legacy_upload_folder):
        os.makedirs(directory, exist_ok=True)
    with connection() as database:
        database.execute("CREATE TABLE IF NOT EXISTS metadata (key TEXT PRIMARY KEY, value TEXT NOT NULL)")
        database.execute("""CREATE TABLE IF NOT EXISTS items (
            sequence INTEGER PRIMARY KEY AUTOINCREMENT,
            id TEXT NOT NULL UNIQUE,
            stored_name TEXT NOT NULL UNIQUE,
            size_bytes INTEGER NOT NULL,
            payload TEXT NOT NULL
        )""")
    os.chmod(paths.database_file, 0o600)
    with connection(write=True) as database:
        if database.execute("SELECT 1 FROM metadata WHERE key='json_imported'").fetchone():
            return
        source = paths.index_file
        if not os.path.exists(source):
            source = os.path.join(paths.legacy_upload_folder, "index.json")
        if os.path.exists(source):
            try:
                with open(source, encoding="utf-8") as legacy_file:
                    records = json.load(legacy_file)
                if not isinstance(records, list):
                    raise ValueError("索引必须是记录列表")
                for item in reversed(records):
                    if not isinstance(item, dict) or not all(
                        isinstance(item.get(key), str) and item[key]
                        for key in ("id", "stored_name", "kind", "original_name", "size_readable", "created_at")
                    ):
                        raise ValueError("索引中存在无效记录")
                    file_path = resolve_storage_path(item["stored_name"])
                    item["size_bytes"] = os.path.getsize(file_path) if file_path and os.path.isfile(file_path) else 0
                    _insert(database, item)
            except (ValueError, sqlite3.IntegrityError) as error:
                raise RuntimeError(f"旧索引无效，已保留原文件，请先恢复备份：{source}") from error
        database.execute("INSERT INTO metadata VALUES ('json_imported', '1')")


def _insert(database, item):
    database.execute(
        "INSERT INTO items (id, stored_name, size_bytes, payload) VALUES (?, ?, ?, ?)",
        (item["id"], item["stored_name"], item["size_bytes"], json.dumps(item, ensure_ascii=False)),
    )


def load_items():
    with connection() as database:
        return [json.loads(row[0]) for row in database.execute("SELECT payload FROM items ORDER BY sequence DESC")]


def get_item(item_id):
    with connection() as database:
        row = database.execute("SELECT payload FROM items WHERE id=?", (item_id,)).fetchone()
        return json.loads(row[0]) if row else None


def get_item_by_filename(filename):
    with connection() as database:
        row = database.execute("SELECT payload FROM items WHERE stored_name=?", (filename,)).fetchone()
        return json.loads(row[0]) if row else None


def add_item_records(items):
    with connection(write=True) as database:
        quota = current_app.config["MAX_STORAGE_BYTES"]
        used = database.execute("SELECT COALESCE(SUM(size_bytes), 0) FROM items").fetchone()[0]
        if quota and used + sum(item["size_bytes"] for item in items) > quota:
            raise RequestEntityTooLarge("存储空间已达到上限，请先删除部分记录")
        for item in items:
            _insert(database, item)


def delete_item_record(item_id):
    with connection(write=True) as database:
        row = database.execute("SELECT payload FROM items WHERE id=?", (item_id,)).fetchone()
        if row is None:
            return None
        database.execute("DELETE FROM items WHERE id=?", (item_id,))
        return json.loads(row[0])


def get_or_create_secret(name, factory):
    with connection(write=True) as database:
        row = database.execute("SELECT value FROM metadata WHERE key=?", (name,)).fetchone()
        if row:
            return row[0]
        value = factory()
        database.execute("INSERT INTO metadata VALUES (?, ?)", (name, value))
        return value


def normalize_storage_name(value):
    return (value or "").replace("\\", "/").lstrip("/")


def resolve_storage_path(name):
    paths = get_paths()
    normalized = normalize_storage_name(name)
    if not normalized:
        return ""
    base = paths.storage_root if normalized.startswith(("files/", "qr/")) else paths.legacy_upload_folder
    candidate = os.path.realpath(os.path.join(base, normalized))
    if os.path.commonpath((os.path.realpath(base), candidate)) != os.path.realpath(base):
        raise ValueError("文件路径超出存储目录")
    return candidate


def delete_item_files(item):
    for key in ("stored_name", "qr_name"):
        path = resolve_storage_path(item.get(key, ""))
        if path:
            try:
                os.remove(path)
            except FileNotFoundError:
                pass
            except OSError:
                logging.getLogger(__name__).exception("清理文件失败：%s", path)


def migrate_existing_storage():
    # Serialize concurrent startups; never modify the original JSON index.
    from .services.items import inspect_file, read_external_link

    with connection(write=True) as database:
        if database.execute("SELECT 1 FROM metadata WHERE key='content_migrated_v2'").fetchone():
            return
        for (payload,) in database.execute("SELECT payload FROM items").fetchall():
            item = json.loads(payload)
            for key, folder in (("stored_name", "files"), ("qr_name", "qr")):
                name = normalize_storage_name(item.get(key, ""))
                if name and not name.startswith(f"{folder}/"):
                    source = resolve_storage_path(name)
                    target_name = f"{folder}/{os.path.basename(name)}"
                    destination = resolve_storage_path(target_name)
                    if os.path.isfile(source) and not os.path.exists(destination):
                        shutil.move(source, destination)
                    item[key] = target_name
            path = resolve_storage_path(item["stored_name"])
            item["size_bytes"] = os.path.getsize(path) if os.path.isfile(path) else 0
            item["kind"], item["mime_type"] = inspect_file(path, item["original_name"])
            item["external_url"] = read_external_link(path) if item["kind"] == "text" else ""
            item.pop("qr_target_url", None)
            database.execute(
                "UPDATE items SET stored_name=?, size_bytes=?, payload=? WHERE id=?",
                (item["stored_name"], item["size_bytes"], json.dumps(item, ensure_ascii=False), item["id"]),
            )
        database.execute("INSERT INTO metadata VALUES ('content_migrated_v2', '1')")
