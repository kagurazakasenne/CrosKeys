# CrosKeys 安装脚本
# 需要管理员权限：CrosKeys 以管理员身份运行，才能禁用/启用触摸板 HID 设备。
# 用法：右键本脚本 →「使用 PowerShell 运行」；或在管理员 PowerShell 中执行：
#   powershell -ExecutionPolicy Bypass -File .\install.ps1

$ErrorActionPreference = 'Stop'

$principal = New-Object Security.Principal.WindowsPrincipal([Security.Principal.WindowsIdentity]::GetCurrent())
if (-not $principal.IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)) {
    Write-Host '需要管理员权限：请右键本脚本选择「以管理员身份运行」，或从管理员 PowerShell 执行。' -ForegroundColor Yellow
    exit 1
}

$src = Join-Path $PSScriptRoot 'CrosKeys.exe'
if (-not (Test-Path $src)) { throw '找不到 CrosKeys.exe，请把本脚本和 CrosKeys.exe 放在同一文件夹。' }

$dir = Join-Path $env:ProgramFiles 'CrosKeys'
$dst = Join-Path $dir 'CrosKeys.exe'
$oldDir = Join-Path $env:LOCALAPPDATA 'Programs\CrosKeys'
$user = "$env:USERDOMAIN\$env:USERNAME"

Write-Host '正在安装 CrosKeys ...'
New-Item -ItemType Directory -Force -Path $dir | Out-Null

# 关闭正在运行的旧实例，避免覆盖失败
Get-Process CrosKeys -ErrorAction SilentlyContinue | Stop-Process -Force
Start-Sleep -Milliseconds 800
Copy-Item $src $dst -Force

# 清理旧版本的用户目录安装（%LOCALAPPDATA%\Programs\CrosKeys）
if ((Test-Path $oldDir) -and ($oldDir -ne $dir)) {
    Remove-Item -Recurse -Force $oldDir -ErrorAction SilentlyContinue
}

# 开始菜单快捷方式
$lnk = Join-Path $env:APPDATA 'Microsoft\Windows\Start Menu\Programs\CrosKeys.lnk'
$ws = New-Object -ComObject WScript.Shell
$sc = $ws.CreateShortcut($lnk)
$sc.TargetPath = $dst
$sc.WorkingDirectory = $dir
$sc.IconLocation = "$dst,0"
$sc.Description = 'CrosKeys - Chromebook 控制中心'
$sc.Save()

# 开机自启：计划任务（登录后延迟 3 秒、以最高权限运行、不弹 UAC）
$action = New-ScheduledTaskAction -Execute $dst -Argument '--minimized' -WorkingDirectory $dir
$trigger = New-ScheduledTaskTrigger -AtLogOn -User $user
$trigger.Delay = 'PT3S'
$prin = New-ScheduledTaskPrincipal -UserId $user -LogonType Interactive -RunLevel Highest
$set = New-ScheduledTaskSettingsSet -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries `
    -StartWhenAvailable -MultipleInstances IgnoreNew -ExecutionTimeLimit ([TimeSpan]::Zero)
Register-ScheduledTask -TaskName 'CrosKeys' -Action $action -Trigger $trigger -Principal $prin `
    -Settings $set -Description 'CrosKeys - Chromebook 控制中心（开机自启）' -Force | Out-Null

# 清理旧的 HKCU Run 自启项（只保留计划任务一个入口）
Remove-ItemProperty -Path 'HKCU:\Software\Microsoft\Windows\CurrentVersion\Run' -Name 'CrosKeys' -ErrorAction SilentlyContinue

# 清理早期的独立背光守护（功能已并入 CrosKeys）
if (Get-ScheduledTask -TaskName 'CrosKbdBacklight' -ErrorAction SilentlyContinue) {
    Unregister-ScheduledTask -TaskName 'CrosKbdBacklight' -Confirm:$false
}
$old = Join-Path $env:ProgramData 'CrosKbdBacklight'
if (Test-Path $old) { Remove-Item -Recurse -Force $old -ErrorAction SilentlyContinue }

# 通过计划任务启动（继承最高权限）
Start-ScheduledTask -TaskName 'CrosKeys'

Write-Host ''
Write-Host '安装完成：' -ForegroundColor Green
Write-Host "  程序位置   $dst"
Write-Host "  开始菜单   $lnk"
Write-Host "  开机自启   计划任务 \CrosKeys（登录后延迟 3 秒，最高权限，参数 --minimized）"
Write-Host '  CrosKeys 已启动，可在系统托盘双击图标打开控制面板。'
