import base64
import io

from qrcode.main import QRCode

def build_qr_image(url):
    qr = QRCode()
    qr.add_data(url)
    qr.make(fit=True)
    return qr.make_image()


def build_qr_bytes(url):
    buffer = io.BytesIO()
    build_qr_image(url).save(buffer, format="PNG")
    return buffer.getvalue()


def build_qr_data_url(url):
    return "data:image/png;base64," + base64.b64encode(build_qr_bytes(url)).decode("ascii")
