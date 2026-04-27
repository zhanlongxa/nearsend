import base64
import io
import os
import uuid

from qrcode.main import QRCode

from ..config import PATHS


def build_qr_image(url):
    qr = QRCode()
    qr.add_data(url)
    qr.make(fit=True)
    return qr.make_image()


def save_qr_for_url(url, prefix="qr"):
    img = build_qr_image(url)
    qr_filename = f"{prefix}-{uuid.uuid4()}.png"
    qr_path = os.path.join(PATHS.qr_folder, qr_filename)
    img.save(qr_path)
    return f"qr/{qr_filename}"


def build_qr_data_url(url):
    img = build_qr_image(url)
    buffer = io.BytesIO()
    img.save(buffer, format="PNG")
    return "data:image/png;base64," + base64.b64encode(buffer.getvalue()).decode("ascii")
