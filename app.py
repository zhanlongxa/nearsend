from lan_transfer import create_app
from lan_transfer.security import pairing_url


app = create_app()


if __name__ == "__main__":
    with app.app_context():
        print("本机配对地址：", pairing_url("http://127.0.0.1:5001/"))
    app.run(host="127.0.0.1", port=5001, debug=False)
