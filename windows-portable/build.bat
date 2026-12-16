@echo off
cd /d "%~dp0"
where uv >nul 2>nul
if not errorlevel 1 (
  uv run --python 3.10 --with-requirements requirements-lock.txt python build.py
) else (
  python build.py
)
