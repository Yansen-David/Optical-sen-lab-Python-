@echo off
chcp 65001 >nul
set PYTHONUTF8=1
set PYTHONIOENCODING=utf-8
cd /d "%~dp0.."

if exist ".venv\Scripts\python.exe" (
    ".venv\Scripts\python.exe" "tools\check_step4.py" --open
) else (
    python "tools\check_step4.py" --open
)

if errorlevel 1 (
    echo.
    echo 检查未通过：请把上面的 FAIL / WARN 行发给我。
) else (
    echo.
    echo 检查完成：如果浏览器没有自动打开，请手动打开上面的报告路径。
)
pause
