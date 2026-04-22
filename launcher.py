import os
import socket
import subprocess
import sys
import threading
import time
import webbrowser

from waitress import serve


def guess_lan_ip():
    try:
        sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        sock.connect(("8.8.8.8", 80))
        ip = sock.getsockname()[0]
        sock.close()
        return ip
    except OSError:
        return "127.0.0.1"


def open_browser_later(url):
    def _open():
        time.sleep(1.2)
        try:
            subprocess.Popen(["open", url])
        except Exception:
            webbrowser.open(url)

    threading.Thread(target=_open, daemon=True).start()


def ensure_workdir():
    # Packaged app should use executable-near directory as working dir.
    if getattr(sys, "frozen", False):
        executable = os.path.abspath(sys.executable)
        if sys.platform == "darwin":
            # .../YourApp.app/Contents/MacOS/<exe> -> use .app's parent dir
            base_dir = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(executable))))
        else:
            # Windows/Linux onefile or onedir: keep data next to exe
            base_dir = os.path.dirname(executable)
    else:
        base_dir = os.path.dirname(os.path.abspath(__file__))
    os.chdir(base_dir)


def is_port_available(port):
    sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    try:
        sock.bind(("0.0.0.0", port))
        return True
    except OSError:
        return False
    finally:
        sock.close()


def pick_port(start_port=5001, max_port=5015):
    for port in range(start_port, max_port + 1):
        if is_port_available(port):
            return port
    return None


def main():
    ensure_workdir()
    default_port = 5001

    host = "0.0.0.0"
    port = default_port if is_port_available(default_port) else pick_port(default_port + 1)
    if port is None:
        # Last fallback: try opening default URL and exit.
        open_browser_later(f"http://127.0.0.1:{default_port}/")
        return

    from app import app

    open_browser_later(f"http://{guess_lan_ip()}:{port}/")
    serve(app, host=host, port=port)


if __name__ == "__main__":
    main()
