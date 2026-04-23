#!/bin/bash
set -e

echo "1. 正在构建前端 Vue 项目..."
cd frontend
npm install
npm run build
cd ..

if [ ! -f "frontend/dist/index.html" ]; then
    echo "错误：前端构建失败，未找到 frontend/dist/index.html"
    exit 1
fi

echo "2. 正在准备打包环境..."
# 自动检测 pip 命令
if command -v pip3 &> /dev/null; then PIP_CMD="pip3"; else PIP_CMD="pip"; fi
$PIP_CMD install pyinstaller

rm -rf build dist

echo "3. 正在使用 PyInstaller 打包应用..."
# 自动检测 pyinstaller 命令
if command -v pyinstaller &> /dev/null; then PY_CMD="pyinstaller"; else PY_CMD="./.venv/bin/pyinstaller"; fi
$PY_CMD --noconfirm 局域网互传.spec

echo "4. 正在生成分发压缩包..."
cd dist
if [[ "$OSTYPE" == "darwin"* ]]; then
    zip -r 局域网互传-mac.zip 局域网互传.app
else
    zip -r 局域网互传-win.zip 局域网互传
fi

echo "构建完成！"
echo "打包结果位于 dist/ 目录。"
