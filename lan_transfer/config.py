import os
import sys
from dataclasses import dataclass


APP_NAME = "局域网互传"


def project_root():
    return os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def get_resource_path(relative_path):
    base_dir = getattr(sys, "_MEIPASS", project_root())
    return os.path.join(base_dir, relative_path)


def resolve_storage_root():
    manual_root = os.getenv("APP_STORAGE_DIR", "").strip()
    if manual_root:
        return manual_root

    if getattr(sys, "frozen", False):
        if sys.platform == "darwin":
            return os.path.expanduser(f"~/Library/Application Support/{APP_NAME}")
        if os.name == "nt":
            base = os.getenv("LOCALAPPDATA", os.path.expanduser("~"))
            return os.path.join(base, APP_NAME)
        return os.path.join(os.path.expanduser("~"), ".local", "share", APP_NAME)

    return os.path.join(project_root(), "storage")


@dataclass(frozen=True)
class AppPaths:
    storage_root: str
    legacy_upload_folder: str
    files_folder: str
    qr_folder: str
    index_file: str
    database_file: str


def build_paths():
    storage_root = resolve_storage_root()
    legacy_upload_folder = (
        os.path.join(project_root(), "uploads")
        if not getattr(sys, "frozen", False)
        else os.path.join(storage_root, "uploads-legacy")
    )
    return AppPaths(
        storage_root=storage_root,
        legacy_upload_folder=legacy_upload_folder,
        files_folder=os.path.join(storage_root, "files"),
        qr_folder=os.path.join(storage_root, "qr"),
        index_file=os.path.join(storage_root, "index.json"),
        database_file=os.path.join(storage_root, "items.sqlite3"),
    )


def get_paths():
    from flask import current_app

    return current_app.config["STORAGE_PATHS"]
