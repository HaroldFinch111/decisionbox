param([switch]$Rebuild)

$ErrorActionPreference = 'Stop'
$project = Split-Path -Parent $PSScriptRoot
Set-Location -LiteralPath $project
$python = Join-Path $project '.venv/Scripts/python.exe'
if (-not (Test-Path -LiteralPath $python)) {
    if (-not (Get-Command python -ErrorAction SilentlyContinue)) {
        throw '请先安装 Python 3.11 或更高版本，并将其加入 PATH。'
    }
    & python -m venv .venv
    if ($LASTEXITCODE -ne 0) { throw '创建 Python 虚拟环境失败。' }
    & $python -m pip install -r backend/requirements.lock.txt
    if ($LASTEXITCODE -ne 0) { throw '安装后端依赖失败，请检查网络。' }
} else {
    & $python -c 'import fastapi, uvicorn, pypdf, defusedxml, httpx, multipart' 2>$null
    if ($LASTEXITCODE -ne 0) {
        & $python -m pip install -r backend/requirements.lock.txt
        if ($LASTEXITCODE -ne 0) { throw '安装后端依赖失败。' }
    }
}
if ($Rebuild -or -not (Test-Path -LiteralPath 'frontend/dist/index.html')) {
    if (-not (Get-Command npm -ErrorAction SilentlyContinue)) {
        throw '构建前端需要 Node.js 20.19+ 或 22.12+，请从 nodejs.org 安装。'
    }
    Push-Location -LiteralPath (Join-Path $project 'frontend')
    try {
        & npm ci --no-audit --no-fund
        if ($LASTEXITCODE -ne 0) { throw '安装前端依赖失败。' }
        & npm run build
        if ($LASTEXITCODE -ne 0) { throw '前端构建失败。' }
    } finally { Pop-Location }
}
if (Get-NetTCPConnection -LocalPort 8765 -State Listen -ErrorAction SilentlyContinue) {
    Write-Host '端口 8765 已在使用。若决策箱已运行，可打开 http://127.0.0.1:8765 。'
    exit 0
}
Write-Host ''
Write-Host '决策箱已准备就绪，请在浏览器打开 http://127.0.0.1:8765'
Write-Host '本窗口保持运行，按 Ctrl+C 停止服务。发送消息会按已保存的模型配置调用服务。'
Write-Host ''
& $python -m uvicorn backend.app:create_app --factory --host 127.0.0.1 --port 8765 --workers 1
exit $LASTEXITCODE
