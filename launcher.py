import socket
import sys
import threading
import webbrowser
from http.client import HTTPConnection

from waitress import create_server


def bind_listener(host="0.0.0.0", ports=range(5001, 5016)):
    for port in ports:
        try:
            return socket.create_server((host, port))
        except OSError as exc:
            last_error = exc
    raise RuntimeError("无法监听 5001–5015 端口，请检查是否已有互传服务运行。") from last_error


def check_homepage(port):
    conn = HTTPConnection("127.0.0.1", port, timeout=10)
    try:
        conn.request("HEAD", "/")
        if conn.getresponse().status != 200:
            raise RuntimeError("首页不可用，请先构建 frontend/dist。")
    finally:
        conn.close()


def main():
    from app import app
    from lan_transfer.security import pairing_url

    with bind_listener() as listener:
        port = listener.getsockname()[1]
        server = create_server(app, sockets=[listener])
        worker = threading.Thread(target=server.run, daemon=True)
        worker.start()
        check_homepage(port)
        with app.app_context():
            url = pairing_url(app.config["PUBLIC_BASE_URL"] or f"http://127.0.0.1:{port}/")

        if sys.platform == "darwin" and getattr(sys, "frozen", False):
            from mac_launcher import run_desktop
            run_desktop(url)
        else:
            if not webbrowser.open(url):
                raise RuntimeError("无法打开网页，请检查默认浏览器设置。")
            worker.join()


if __name__ == "__main__":
    main()
