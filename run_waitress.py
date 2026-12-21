import os
import signal
import sys

from waitress import create_server

from app import app
from lan_transfer.security import pairing_url
from lan_transfer.services.network import guess_lan_ip

if __name__ == "__main__":
    host = os.getenv("APP_HOST", "0.0.0.0")
    port = int(os.getenv("APP_PORT", "5001"))
    server = create_server(app, host=host, port=port)
    with app.app_context():
        url = pairing_url(app.config["PUBLIC_BASE_URL"] or f"http://{guess_lan_ip()}:{port}/")
        print("配对地址（请勿分享给不可信设备）：", url, flush=True)

    def shutdown(_signum=None, _frame=None):
        try:
            server.close()
        finally:
            sys.exit(0)

    signal.signal(signal.SIGINT, shutdown)
    signal.signal(signal.SIGTERM, shutdown)
    if hasattr(signal, "SIGHUP"):
        signal.signal(signal.SIGHUP, shutdown)

    server.run()
