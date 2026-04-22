import os
import signal
import sys

from waitress import create_server

from app import app

if __name__ == "__main__":
    host = os.getenv("APP_HOST", "0.0.0.0")
    port = int(os.getenv("APP_PORT", "5001"))
    server = create_server(app, host=host, port=port)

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