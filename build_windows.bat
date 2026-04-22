@echo off
setlocal enabledelayedexpansion
chcp 65001 >nul

cd /d "%~dp0"

echo [1/4] 创建虚拟环境...
if not exist ".venv-win" (
    py -3 -m venv .venv-win
    if errorlevel 1 (
        echo 创建虚拟环境失败，请先安装 Python 3.10+（并勾选 Add Python to PATH）
        pause
        exit /b 1
    )
)

echo [2/4] 安装依赖...
call ".venv-win\Scripts\python.exe" -m pip install --upgrade pip
call ".venv-win\Scripts\python.exe" -m pip install -r requirements.txt pyinstaller
if errorlevel 1 (
    echo 安装依赖失败
    pause
    exit /b 1
)

echo [3/4] 开始打包 exe...
call ".venv-win\Scripts\pyinstaller.exe" --noconfirm --windowed --name "局域网互传" launcher.py
if errorlevel 1 (
    echo 打包失败
    pause
    exit /b 1
)

echo [4/4] 生成发布目录...
if exist "release-win" rmdir /s /q "release-win"
mkdir "release-win"
xcopy /e /i /y "dist\局域网互传" "release-win\局域网互传" >nul
copy /y "windows_readme.txt" "release-win\使用说明.txt" >nul

echo.
echo 打包完成！
echo 产物目录: %cd%\release-win\局域网互传
echo 可将 release-win 整个文件夹打包发给他人。
echo.
pause
