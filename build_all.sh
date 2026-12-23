#!/bin/bash
set -e

cd "$(dirname "$0")"

echo "1. 正在构建前端 Vue 项目..."
cd frontend
npm ci
npm run build
cd ..

if [ ! -f "frontend/dist/index.html" ]; then
  echo "错误：前端构建失败，未找到 frontend/dist/index.html"
  exit 1
fi

echo "2. 正在准备 Python 打包环境..."
if [ ! -d ".venv" ]; then
  python3 -m venv .venv
fi
.venv/bin/python -m pip install --upgrade pip
.venv/bin/python -m pip install -r requirements.txt pyinstaller

echo "3. 正在使用 PyInstaller 打包应用..."
rm -rf build dist
ICON_FILE="app_icon.ico"
if [[ "$OSTYPE" == "darwin"* ]]; then
  ICON_FILE="icon.icns"
fi
.venv/bin/pyinstaller \
  --noconfirm \
  --windowed \
  --name "近传 NearSend" \
  --osx-bundle-identifier com.zhanlongxa.nearsend \
  --icon "$ICON_FILE" \
  --add-data "frontend/dist:frontend/dist" \
  launcher.py

echo "4. 正在生成分发压缩包..."
cd dist
if [[ "$OSTYPE" == "darwin"* ]]; then
  zip -r "近传 NearSend-mac.zip" "近传 NearSend.app"
else
  zip -r "近传 NearSend-win.zip" "近传 NearSend"
fi

echo "构建完成！"
echo "打包结果位于 dist/ 目录。"
