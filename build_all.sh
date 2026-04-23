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
./.venv/bin/pip install pyinstaller
rm -rf build dist

echo "3. 正在使用 PyInstaller 打包应用..."
./.venv/bin/pyinstaller --noconfirm 局域网互传.spec

echo "4. 正在生成分发压缩包..."
cd dist
if [[ "$OSTYPE" == "darwin"* ]]; then
    zip -r 局域网互传-mac.zip 局域网互传.app
else
    zip -r 局域网互传-win.zip 局域网互传
fi

echo "构建完成！"
echo "打包结果位于 dist/ 目录。"
