# 近传 NearSend

使用 Flask、Waitress 和 Vue 3 在同一局域网的电脑与手机之间传输文件、图片和文字。支持批量上传、文本复制、二维码和历史记录。

## 本地运行

需要 Python 3.11+、Node.js 22.12+；前端使用 npm 锁文件安装。

```sh
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
cd frontend
npm ci
npm run build
cd ..
python launcher.py
```

Windows 激活命令为 `.venv\Scripts\activate`。`launcher.py` 会选择 5001–5015 范围内的可用端口，并自动打开已带配对信息的浏览器地址。其他设备扫描页面上的入口二维码即可连接。

也可运行 `python run_waitress.py`，在终端复制其输出的配对地址。直接运行 `python app.py` 仅用于本机调试，默认不启用调试器、不向局域网开放。

## 桌面启动

macOS 双击「近传 NearSend.app」后，服务确认首页可用再打开默认浏览器。本机默认使用 127.0.0.1，手机仍通过局域网二维码连接。关闭网页不会停止服务，点 Dock 图标或再次双击应用即可重新打开网页。选中应用后按 ⌘Q 退出服务。

从源码运行时，macOS 可双击 `start.command` 安装依赖并启动。重复点击图标重新打开网页需要使用打包的 .app。

## 配对与分享

- 列表、上传、删除、二维码接口及未分享的文件均需要配对。配对会话默认有效 12 小时。
- 入口二维码包含授权信息，请只向可信设备展示。启动器会自动完成本机配对；也可以用 `APP_ACCESS_TOKEN` 指定访问口令。
- 普通文件二维码提供单文件下载权限，默认一小时有效，不授予列表、上传或删除权限。过期后请在已配对的页面重新生成；删除记录会立即使该文件链接失效。
- 文本本身是完整 HTTP/HTTPS 网址时，二维码直接打开该网址。多行文本和无法容纳进二维码的长网址会打开完整文本文件，不会截断内容。
- HTML、SVG 和其他普通文件强制下载；只有经实际内容验证的光栅图片，以及以 `text/plain` 返回的文本允许预览。仅改扩展名不能获得图片预览权限。
- 默认使用 HTTP；需要保护传输内容时，请在可信网络使用，或通过配置好的 HTTPS 反向代理访问。

## 存储与升级

开发运行时数据保存在 `storage/`；为保留旧版记录，打包版继续使用系统应用数据目录：macOS 为 `~/Library/Application Support/局域网互传`，Windows 为 `%LOCALAPPDATA%\局域网互传`。

记录保存在 `items.sqlite3`，文件保存在 `files/`。新增和删除使用 SQLite 事务，支持多线程、多进程访问；批量上传发生失败时会回滚本次记录并清理文件。

首次升级会自动导入旧 `index.json` 或旧 `uploads/index.json`，保留原 JSON 文件，并迁移旧文件路径。导入只执行一次；旧索引损坏时会停止启动并提示恢复，避免覆盖历史记录。旧版保存的二维码图片不再使用，请在新页面重新生成。

备份前请先停止服务，再复制整个存储目录（包含数据库及可能存在的 `-wal`、`-shm` 文件）。数据库内含配对凭证，请勿公开备份。旧 JSON 仅用于迁移和备份，升级后的新记录不会再写入 JSON。

## 配置

| 环境变量 | 默认值 | 用途 |
| --- | --- | --- |
| `APP_STORAGE_DIR` | 根据运行平台选择 | 数据存储目录，建议使用绝对路径 |
| `APP_HOST` | `0.0.0.0` | `run_waitress.py` 的监听地址 |
| `APP_PORT` | `5001` | `run_waitress.py` 的监听端口 |
| `APP_LAN_IP` | 自动检测 | 指定二维码中使用的局域网 IP |
| `APP_PUBLIC_BASE_URL` | 根据访问地址和局域网 IP 选择 | 固定分享基址，如 `http://192.168.1.20:5001/`，优先于自动检测 |
| `APP_ACCESS_TOKEN` | 首次启动随机生成并保存在数据库 | 自定义访问口令，最长 256 个字符 |
| `APP_MAX_UPLOAD_BYTES` | `134217728`（128 MiB） | 单次请求体上限，包含表单开销 |
| `APP_MAX_STORAGE_BYTES` | `2147483648`（2 GiB） | 文件总容量上限；`0` 表示不限制 |
| `APP_SHARE_TTL_SECONDS` | `3600` | 单文件分享链接有效秒数 |
| `APP_COOKIE_SECURE` | `0` | HTTPS 部署时设为 `1` |

每次最多上传 20 个文件，文字最长 65536 个字符，标签最长 80 个字符。限制不满足时返回 JSON 错误；长文件名仅作为元数据保留，不参与磁盘文件命名。

## 前端开发与测试

先运行 `python run_waitress.py`，再在 `frontend/` 运行 `npm run dev`。Vite 将 API 和文件请求代理到 `127.0.0.1:5001`。从终端配对地址取出 `#pair=...` 并加到 Vite 页面地址后，或在页面输入配置的访问口令完成配对。

```sh
python -m unittest discover -s tests -v
cd frontend
npm ci
npm test
npm run build
```

测试覆盖并发提交和删除、并发容量限制、旧数据迁移、文件预览安全、配对权限、分享有效期、二维码完整性、输入校验及全文复制失败。GitHub Actions 会在 macOS 和 Windows 上先运行测试，再生成安装包。

打包：macOS 使用 `./build_all.sh`；Windows 使用 `build_windows.bat`。
