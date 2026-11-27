@echo off
where uv >nul 2>nul
if errorlevel 1 (
    echo [brotato-agent-kit] uv is not installed.
    echo Install via PowerShell:
    echo   powershell -ExecutionPolicy ByPass -c "irm https://astral.sh/uv/install.ps1 | iex"
    echo Then restart your terminal / Harness and re-run bootstrap.cmd.
    exit /b 1
)
uv sync
uv run brotato-kit setup --check --json
echo.
echo To apply mod deployment / user config merge, run:
echo   uv run brotato-kit setup --yes
