@echo off
setlocal enabledelayedexpansion
chcp 65001 >nul

cd /d "%~dp0"

echo [1/5] 构建前端 Vue 项目...
cd frontend
call npm ci
if errorlevel 1 (
    echo 前端依赖安装失败
    pause
    exit /b 1
)
call npm run build
if errorlevel 1 (
    echo 前端构建失败
    pause
    exit /b 1
)
cd ..

echo [2/5] 创建虚拟环境...
if not exist ".venv-win" (
    py -3 -m venv .venv-win
    if errorlevel 1 (
        echo 创建虚拟环境失败，请先安装 Python 3.10+（并勾选 Add Python to PATH）
        pause
        exit /b 1
    )
)

echo [3/5] 安装依赖...
call ".venv-win\Scripts\python.exe" -m pip install --upgrade pip
call ".venv-win\Scripts\python.exe" -m pip install -r requirements.txt pyinstaller
if errorlevel 1 (
    echo 安装依赖失败
    pause
    exit /b 1
)

echo [4/5] 开始打包 exe...
call ".venv-win\Scripts\pyinstaller.exe" --noconfirm --windowed --name "近传 NearSend" --icon "app_icon.ico" --add-data "frontend\dist;frontend\dist" launcher.py
if errorlevel 1 (
    echo 打包失败
    pause
    exit /b 1
)

echo [5/5] 生成发布目录...
if exist "release-win" rmdir /s /q "release-win"
mkdir "release-win"
xcopy /e /i /y "dist\近传 NearSend" "release-win\近传 NearSend" >nul
copy /y "windows_readme.txt" "release-win\使用说明.txt" >nul

echo.
echo 打包完成！
echo 产物目录: %cd%\release-win\近传 NearSend
echo 可将 release-win 整个文件夹打包发给他人。
echo.
pause
