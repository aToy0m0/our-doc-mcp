@echo off
REM MCPサーバー起動スクリプト（Windows用）

cd /d "%~dp0"

REM .envファイルの存在確認
if not exist .env (
    echo Error: .env file not found
    echo Please create .env file from .env.example:
    echo   copy .env.example .env
    echo   REM Edit .env with your credentials
    exit /b 1
)

REM .envファイル読み込み
echo Loading environment variables from .env...
for /f "usebackq tokens=*" %%a in (.env) do (
    set "line=%%a"
    setlocal enabledelayedexpansion
    if not "!line:~0,1!"=="#" (
        if not "!line!"=="" (
            set "%%a"
        )
    )
    endlocal
)

echo Starting MCP Server...
echo   Data source: %DATASOURCE_TYPE%
if "%DATASOURCE_TYPE%"=="s3" (
    echo   S3 Bucket: %S3_BUCKET%
    echo   AWS Region: %AWS_REGION%
)
echo   Host: %MCP_HOST%
echo   Port: %MCP_PORT%
echo.

REM サーバー起動
uv run our-doc-mcp-server --http
