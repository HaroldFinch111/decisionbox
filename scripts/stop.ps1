$ErrorActionPreference = 'Stop'
$project = Split-Path -Parent $PSScriptRoot
$prefix = '"' + (Join-Path $project '.venv\Scripts\python.exe') + '" -m uvicorn backend.app:create_app '
$connections = @(Get-NetTCPConnection -LocalAddress 127.0.0.1 -LocalPort 8765 -State Listen -ErrorAction SilentlyContinue)
if ($connections.Count -eq 0) {
    Write-Host '决策箱当前没有监听本机端口。'
    exit 0
}
$service = Get-CimInstance Win32_Process -Filter "ProcessId = $($connections[0].OwningProcess)"
if (-not $service.CommandLine.StartsWith($prefix, [System.StringComparison]::OrdinalIgnoreCase)) {
    throw '端口由其他程序占用，未停止任何进程。'
}
$parent = Get-CimInstance Win32_Process -Filter "ProcessId = $($service.ParentProcessId)" -ErrorAction SilentlyContinue
Stop-Process -Id $service.ProcessId
if ($parent -and $parent.CommandLine -and $parent.CommandLine.StartsWith($prefix, [System.StringComparison]::OrdinalIgnoreCase)) {
    Stop-Process -Id $parent.ProcessId -ErrorAction SilentlyContinue
}
Write-Host '决策箱服务已停止，数据保留。正在执行的任务会在下次启动时按恢复策略处理。'
