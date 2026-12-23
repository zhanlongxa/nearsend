import io
import json
import os
import sqlite3
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from unittest.mock import patch
from urllib.parse import urlsplit

from PIL import Image

from lan_transfer import create_app
from lan_transfer.config import AppPaths
from lan_transfer.storage import load_items


def storage_paths(root):
    return AppPaths(
        storage_root=str(root), legacy_upload_folder=str(root / "legacy"),
        files_folder=str(root / "files"), qr_folder=str(root / "qr"),
        index_file=str(root / "index.json"), database_file=str(root / "items.sqlite3"),
    )


class TransferTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name)
        self.config = {
            "TESTING": True, "STORAGE_PATHS": storage_paths(self.root),
            "SECRET_KEY": "test-session-secret", "ACCESS_TOKEN": "test-access-token",
            "PUBLIC_BASE_URL": "http://192.168.1.10:5001/",
        }
        self.app = create_app(self.config)
        self.client = self.app.test_client()
        self.assertEqual(self.client.post("/api/pair", json={"token": "test-access-token"}).status_code, 200)

    def create_text(self, text="sample", client=None, **options):
        response = (client or self.client).post("/generate_text_qr", json={"text": text}, **options)
        self.assertEqual(response.status_code, 200, response.get_data(as_text=True))
        return response.get_json()["item"]

    def upload(self, name, content=b"sample"):
        response = self.client.post("/upload", data={"files": (io.BytesIO(content), name)})
        self.assertEqual(response.status_code, 200, response.get_data(as_text=True))
        return response.get_json()["item"]

    def records(self):
        with self.app.app_context():
            return load_items()

    @staticmethod
    def local_path(url):
        parsed = urlsplit(url)
        return parsed.path + ("?" + parsed.query if parsed.query else "")

    def test_preview_address_is_stable_and_requires_pairing(self):
        item = self.upload("test.txt")
        first = self.client.get("/api/items").get_json()["items"][0]
        second = self.client.get("/api/items").get_json()["items"][0]
        self.assertEqual(first["previewUrl"], second["previewUrl"])
        self.assertNotIn("share=", first["previewUrl"])
        path = urlsplit(first["previewUrl"]).path
        self.assertEqual(self.app.test_client().get(path).status_code, 401)
        response = self.client.get(path)
        self.assertEqual(response.status_code, 200)
        self.assertIn("private", response.headers["Cache-Control"])
        response.close()

    def test_concurrent_uploads_and_texts_keep_every_record(self):
        def submit(index):
            with self.app.test_client() as client:
                headers = {"Authorization": "Bearer test-access-token"}
                if index % 2:
                    response = client.post("/upload", data={"files": (io.BytesIO(b"file"), "same-name.txt")}, headers=headers)
                else:
                    response = client.post("/generate_text_qr", json={"text": f"record {index}"}, headers=headers)
                self.assertEqual(response.status_code, 200)
                return response.get_json()["item"]["id"]

        with ThreadPoolExecutor(max_workers=8) as workers:
            identifiers = list(workers.map(submit, range(40)))
        self.assertEqual(len(set(identifiers)), 40)
        self.assertEqual({item["id"] for item in self.records()}, set(identifiers))
        self.assertEqual(len(list((self.root / "files").iterdir())), 40)
        restarted = create_app(self.config)
        with restarted.app_context():
            self.assertEqual(len(load_items()), 40)

    def test_concurrent_deletes_do_not_overwrite_new_records(self):
        originals = [self.create_text(str(index))["id"] for index in range(10)]

        def mutate(index):
            with self.app.test_client() as client:
                headers = {"Authorization": "Bearer test-access-token"}
                if index < 10:
                    response = client.delete("/api/items/" + originals[index], headers=headers)
                else:
                    response = client.post("/generate_text_qr", json={"text": str(index)}, headers=headers)
                self.assertEqual(response.status_code, 200)

        with ThreadPoolExecutor(max_workers=8) as workers:
            list(workers.map(mutate, range(30)))
        records = self.records()
        self.assertEqual(len(records), 20)
        self.assertFalse(set(originals) & {item["id"] for item in records})
        self.assertEqual(len(list((self.root / "files").iterdir())), 20)

    def test_batch_quota_failure_rolls_back_records_and_files(self):
        self.app.config["MAX_STORAGE_BYTES"] = 10
        response = self.client.post("/upload", data={"files": [
            (io.BytesIO(b"123456"), "one.txt"), (io.BytesIO(b"abcdef"), "two.txt"),
        ]})
        self.assertEqual(response.status_code, 413)
        self.assertEqual(self.records(), [])
        self.assertEqual(list((self.root / "files").iterdir()), [])

    def test_concurrent_requests_cannot_exceed_storage_quota(self):
        self.app.config["MAX_STORAGE_BYTES"] = 10

        def submit(_):
            with self.app.test_client() as client:
                return client.post("/generate_text_qr", json={"text": "123456"}, headers={"Authorization": "Bearer test-access-token"}).status_code

        with ThreadPoolExecutor(max_workers=2) as workers:
            statuses = sorted(workers.map(submit, range(2)))
        self.assertEqual(statuses, [200, 413])
        self.assertEqual(len(self.records()), 1)
        self.assertEqual(len(list((self.root / "files").iterdir())), 1)

    def test_database_failure_does_not_leave_uploaded_files(self):
        with patch("lan_transfer.services.items.add_item_records", side_effect=sqlite3.OperationalError("test failure")):
            with self.assertLogs(self.app.logger, level="ERROR"):
                response = self.client.post("/upload", data={"files": (io.BytesIO(b"sample"), "test.txt")})
        self.assertEqual(response.status_code, 503)
        self.assertEqual(self.records(), [])
        self.assertEqual(list((self.root / "files").iterdir()), [])

    def test_html_svg_and_fake_images_download_without_inline_execution(self):
        for name, content in [
            ("review.html", b"<!doctype html><title>fixture</title>"),
            ("review.svg", b'<svg xmlns="http://www.w3.org/2000/svg"/>'),
            ("review.png", b"<!doctype html><title>not an image</title>"),
        ]:
            with self.subTest(name=name):
                item = self.upload(name, content)
                self.assertEqual(item["kind"], "file")
                response = self.app.test_client().get(self.local_path(item["fileUrl"]))
                self.assertEqual(response.status_code, 200)
                self.assertEqual(response.mimetype, "application/octet-stream")
                self.assertTrue(response.headers["Content-Disposition"].startswith("attachment;"))
                self.assertIn("sandbox", response.headers["Content-Security-Policy"])
                self.assertEqual(response.headers["X-Content-Type-Options"], "nosniff")
                response.close()

    def test_upload_does_not_scan_unrelated_image_plugins(self):
        with patch.object(Image, "init", side_effect=AssertionError("full plugin scan")):
            self.assertEqual(self.upload("document.png", b"%PDF-1.7")["kind"], "file")
        for fmt in ("PNG", "JPEG", "GIF", "WEBP", "BMP", "TIFF", "ICO"):
            with self.subTest(fmt=fmt):
                buffer = io.BytesIO()
                Image.new("RGB", (32, 32)).save(buffer, format=fmt)
                self.assertEqual(self.upload("unknown.bin", buffer.getvalue())["kind"], "image")

    def test_verified_raster_image_and_text_keep_safe_preview_types(self):
        buffer = io.BytesIO()
        Image.new("RGB", (2, 2)).save(buffer, format="PNG")
        image = self.upload("picture.png", buffer.getvalue())
        response = self.client.get(self.local_path(image["fileUrl"]))
        self.assertEqual(image["kind"], "image")
        self.assertEqual(response.mimetype, "image/png")
        self.assertTrue(response.headers["Content-Disposition"].startswith("inline;"))
        response.close()
        text = self.upload("plain.txt", b"<html>display as text</html>")
        response = self.client.get(self.local_path(text["fileUrl"]))
        self.assertEqual(response.mimetype, "text/plain")
        response.close()

    def test_long_original_filename_is_preserved_without_becoming_disk_name(self):
        name = "a" * 226 + ".txt"
        item = self.upload(name)
        self.assertEqual(item["originalName"], name)
        self.assertLess(len(Path(self.records()[0]["stored_name"]).name), 50)
        response = self.client.get(self.local_path(item["fileUrl"]))
        self.assertEqual(response.status_code, 200)
        self.assertIn(name, response.headers["Content-Disposition"])
        response.close()

    def test_anonymous_clients_cannot_list_upload_delete_or_read_unshared_files(self):
        item = self.create_text()
        anonymous = self.app.test_client()
        for response in (
            anonymous.get("/api/items"), anonymous.get("/api/config"),
            anonymous.post("/generate_text_qr", json={"text": "untrusted"}),
            anonymous.post("/upload", data={"files": (io.BytesIO(b"x"), "x.txt")}),
            anonymous.delete("/api/items/" + item["id"]),
            anonymous.get(urlsplit(item["fileUrl"]).path),
        ):
            self.assertEqual(response.status_code, 401)
        self.assertEqual(len(self.records()), 1)

    def test_download_share_is_read_only_scoped_and_expires(self):
        first, second = self.create_text("first"), self.create_text("second")
        anonymous = self.app.test_client()
        response = anonymous.get(self.local_path(first["fileUrl"]))
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.get_data(), b"first")
        response.close()
        stolen_query = urlsplit(first["fileUrl"]).query
        self.assertEqual(anonymous.get(urlsplit(second["fileUrl"]).path + "?" + stolen_query).status_code, 401)
        self.assertEqual(anonymous.delete("/api/items/" + first["id"] + "?" + stolen_query).status_code, 401)
        self.app.config["SHARE_TTL_SECONDS"] = -1
        self.assertEqual(anonymous.get(self.local_path(first["fileUrl"])).status_code, 401)

    def test_pairing_and_cross_site_protection(self):
        anonymous = self.app.test_client()
        self.assertFalse(anonymous.get("/api/session").get_json()["paired"])
        self.assertEqual(anonymous.post("/api/pair", json={"token": "错误口令"}).status_code, 401)
        self.assertEqual(anonymous.post("/api/pair", json={"token": "test-access-token"}, headers={"Origin": "http://untrusted.invalid"}).status_code, 403)
        response = anonymous.post("/api/pair", json={"token": "test-access-token"})
        self.assertEqual(response.status_code, 200)
        self.assertIn("HttpOnly", response.headers["Set-Cookie"])
        self.assertIn("SameSite=Strict", response.headers["Set-Cookie"])
        self.assertEqual(anonymous.get("/api/items").status_code, 200)
        self.assertEqual(anonymous.post("/generate_text_qr", json={"text": "x"}, headers={"Origin": "http://untrusted.invalid"}).status_code, 403)

    def test_long_and_multiline_urls_are_not_reinterpreted_from_preview(self):
        url = "https://example.com/" + "a" * 581
        response = self.client.post("/generate_text_qr", json={"text": url}).get_json()
        self.assertEqual(response["qrTargetUrl"], url)
        self.assertEqual(response["item"]["qrTargetUrl"], url)
        first_line = "https://example.com/" + "a" * (500 - len("https://example.com/"))
        multiline = self.create_text(first_line + "\nbody")
        self.assertFalse(multiline["isExternalLink"])
        self.assertIn("/uploads/files/", multiline["qrTargetUrl"])
        self.assertEqual(self.records()[1]["external_url"], url)

    def test_over_capacity_url_links_to_complete_text_instead_of_truncating(self):
        url = "https://example.com/" + "a" * 3000
        item = self.create_text(url)
        self.assertFalse(item["isExternalLink"])
        self.assertIn("/uploads/files/", item["qrTargetUrl"])
        qr = self.client.get(urlsplit(item["qrCodeUrl"]).path)
        self.assertEqual(qr.status_code, 200)
        self.assertEqual(qr.mimetype, "image/png")
        text = self.app.test_client().get(self.local_path(item["qrTargetUrl"]))
        self.assertEqual(text.get_data(as_text=True), url)
        text.close()

    def test_qr_uses_current_public_address_and_get_does_not_write_records(self):
        self.app.config["PUBLIC_BASE_URL"] = ""
        with patch.dict(os.environ, {"APP_LAN_IP": "192.168.1.25"}), patch("lan_transfer.services.items.guess_lan_ip", return_value="192.168.1.25"):
            item = self.create_text("not a link", base_url="http://127.0.0.1:5001/", headers={"Authorization": "Bearer test-access-token"})
            self.assertTrue(item["fileUrl"].startswith("http://127.0.0.1:5001/"))
            self.assertTrue(item["qrTargetUrl"].startswith("http://192.168.1.25:5001/"))
            before = self.records()
            self.app.config["PUBLIC_BASE_URL"] = "http://192.168.1.30:5010/"
            with patch("lan_transfer.routes.api.build_qr_bytes", return_value=b"png") as encode:
                response = self.client.get(urlsplit(item["qrCodeUrl"]).path)
                self.assertEqual(response.status_code, 200)
                self.assertTrue(encode.call_args.args[0].startswith("http://192.168.1.30:5010/"))
            self.client.get("/api/items")
            self.assertEqual(self.records(), before)
            self.assertEqual(list((self.root / "qr").iterdir()), [])

    def test_invalid_input_returns_json_client_errors(self):
        for payload in (["text"], {"text": 123}, {"text": "x", "keyword": 123}, {"text": ""}, {"text": "x" * 65537}, {"text": "x", "keyword": "x" * 81}):
            with self.subTest(payload_type=type(payload).__name__):
                response = self.client.post("/generate_text_qr", json=payload)
                self.assertEqual(response.status_code, 400)
                self.assertIn("error", response.get_json())
        self.app.config["MAX_CONTENT_LENGTH"] = 1024
        response = self.client.post("/upload", data={"files": (io.BytesIO(b"x" * 2048), "large.txt")})
        self.assertEqual(response.status_code, 413)
        self.assertIn("error", response.get_json())


class MigrationTests(unittest.TestCase):
    def test_concurrent_startups_share_one_initialization_and_pairing_secret(self):
        with tempfile.TemporaryDirectory() as temporary:
            config = {"TESTING": True, "STORAGE_PATHS": storage_paths(Path(temporary))}
            with ThreadPoolExecutor(max_workers=2) as workers:
                applications = list(workers.map(lambda _: create_app(config), range(2)))
            self.assertEqual(applications[0].secret_key, applications[1].secret_key)
            self.assertEqual(applications[0].config["ACCESS_TOKEN"], applications[1].config["ACCESS_TOKEN"])

    def test_legacy_import_preserves_json_order_and_complete_text_target(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            (root / "legacy").mkdir()
            url = "https://example.com/" + "a" * 581
            (root / "legacy" / "old.txt").write_text(url, encoding="utf-8")
            legacy = [{
                "id": "legacy-item", "kind": "text", "original_name": "old.txt", "stored_name": "old.txt",
                "qr_name": "missing.png", "text_preview": url[:500], "qr_target_url": url[:500],
                "size_readable": "1 KB", "created_at": "2026-01-01 00:00:00",
            }]
            index = json.dumps(legacy)
            (root / "legacy" / "index.json").write_text(index, encoding="utf-8")
            config = {"TESTING": True, "STORAGE_PATHS": storage_paths(root), "ACCESS_TOKEN": "migration-token"}
            app = create_app(config)
            with app.app_context():
                migrated = load_items()
            self.assertEqual(len(migrated), 1)
            self.assertEqual(migrated[0]["external_url"], url)
            self.assertEqual(migrated[0]["stored_name"], "files/old.txt")
            self.assertEqual((root / "files" / "old.txt").read_text(), url)
            self.assertEqual((root / "legacy" / "index.json").read_text(), index)
            restarted = create_app(config)
            with restarted.app_context():
                self.assertEqual(load_items(), migrated)
            self.assertEqual(app.secret_key, restarted.secret_key)

    def test_corrupt_legacy_index_is_preserved_and_import_can_be_retried(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            index = root / "index.json"
            broken = '[{"id":"existing-record"'
            index.write_text(broken)
            config = {"TESTING": True, "STORAGE_PATHS": storage_paths(root)}
            with self.assertRaisesRegex(RuntimeError, "旧索引无效"):
                create_app(config)
            self.assertEqual(index.read_text(), broken)
            index.write_text("[]")
            app = create_app(config)
            with app.app_context():
                self.assertEqual(load_items(), [])


if __name__ == "__main__":
    unittest.main()
