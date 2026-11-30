# Read-only local diagnostic. No elevation, service changes, passwords, or configuration export.
param(
    [string]$ServerIPv4 = '',
    [string]$ReportPath = ''
)
$ErrorActionPreference = 'Stop'
. (Join-Path $PSScriptRoot 'RemoteStartupState.ps1')
if ($ServerIPv4) {
    $ip = $null
    if (-not [System.Net.IPAddress]::TryParse($ServerIPv4, [ref]$ip) -or
        $ip.AddressFamily -ne [System.Net.Sockets.AddressFamily]::InterNetwork -or
        $ip.ToString() -ne $ServerIPv4) { throw 'Enter a numeric private IPv4 address.' }
    $b = $ip.GetAddressBytes()
    if (-not ($b[0] -eq 10 -or
        ($b[0] -eq 172 -and $b[1] -ge 16 -and $b[1] -le 31) -or
        ($b[0] -eq 192 -and $b[1] -eq 168) -or
        ($b[0] -eq 100 -and $b[1] -ge 64 -and $b[1] -le 127))) {
        throw 'Only an explicitly authorized private or VPN IPv4 is permitted.'
    }
}
$os = Get-CimInstance Win32_OperatingSystem
$service = Get-CimInstance Win32_Service -Filter "Name='Remote'"
$legacy = Get-Service -Name 'RustDesk' -ErrorAction SilentlyContinue
$programDirs = @($env:ProgramFiles, ${env:ProgramFiles(x86)}) | Where-Object { $_ }
$exePresent = @($programDirs | Where-Object { Test-Path (Join-Path $_ 'Remote\Remote.exe') -PathType Leaf }).Count -gt 0
# Inspect only the existence of known stock installation markers; never export values.
$legacyExePresent = @($programDirs | Where-Object { Test-Path (Join-Path $_ 'RustDesk\RustDesk.exe') -PathType Leaf }).Count -gt 0
$legacyRegistryPaths = @(
    'Registry::HKEY_LOCAL_MACHINE\SOFTWARE\RustDesk\InstallState\RustDesk',
    'Registry::HKEY_LOCAL_MACHINE\SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall\RustDesk',
    'Registry::HKEY_LOCAL_MACHINE\SOFTWARE\WOW6432Node\Microsoft\Windows\CurrentVersion\Uninstall\RustDesk',
    'Registry::HKEY_CLASSES_ROOT\.rustdesk'
)
$legacyRegistryPresent = @($legacyRegistryPaths | Where-Object { Test-Path -LiteralPath $_ }).Count -gt 0
$legacyFootprint = Get-RustDeskFootprintPresent -ServicePresent ([bool]$legacy) -ExecutablePresent $legacyExePresent -RegistryPresent $legacyRegistryPresent
$ports = @()
if ($ServerIPv4) {
    foreach ($port in @(21115,21116,21117)) {
        $client = [System.Net.Sockets.TcpClient]::new()
        $reachable = $false
        try {
            $task = $client.ConnectAsync($ServerIPv4, $port)
            $reachable = $task.Wait(2000) -and $client.Connected
        } catch { $reachable = $false }
        finally { $client.Dispose() }
        $ports += [ordered]@{ tcp_port = $port; reachable = $reachable }
    }
}
$r = [ordered]@{
    windows_build = [string]$os.BuildNumber
    architecture = [string]$os.OSArchitecture
    remote_service_present = [bool]$service
    remote_service_state = if ($service) { [string]$service.State } else { 'NOT INSTALLED' }
    remote_service_start_mode = if ($service) { [string]$service.StartMode } else { 'NOT INSTALLED' }
    remote_startup_assessment = Get-RemoteStartupState -Present ([bool]$service) -State ([string]$service.State) -StartMode ([string]$service.StartMode)
    remote_executable_present = $exePresent
    rustdesk_service_present = [bool]$legacy
    rustdesk_executable_present = $legacyExePresent
    rustdesk_registry_marker_present = $legacyRegistryPresent
    rustdesk_footprint_present = $legacyFootprint
    cohabitation_approval = 'NOT VALIDATED'
    installation_assessment = Get-RemoteInstallationAssessment -ServicePresent ([bool]$service) -ExecutablePresent $exePresent -LegacyPresent $legacyFootprint
    assessment_scope = 'READ-ONLY METADATA; NOT AN INSTALLATION OR SESSION APPROVAL'
    network_checks = if ($ServerIPv4) { 'TCP ONLY' } else { 'NOT REQUESTED' }
    tcp_results = $ports
    unattended_session = 'NOT TESTED'
    windows_login_screen = 'NOT TESTED'
    reboot = 'NOT TESTED'
}
$json = $r | ConvertTo-Json -Depth 5
if ($ReportPath) { $json | Set-Content -LiteralPath $ReportPath -Encoding utf8 }
$json
