param(
    [Parameter(Mandatory=$true)][string]$MsiPath,
    [Parameter(Mandatory=$true)][string]$ExpectedExe,
    [Parameter(Mandatory=$true)][string]$ReportDir
)
$ErrorActionPreference = 'Stop'
$msi = (Resolve-Path $MsiPath).Path
$sourceExe = (Resolve-Path $ExpectedExe).Path
$report = (Resolve-Path $ReportDir).Path
$target = Join-Path ([System.IO.Path]::GetTempPath()) ("remote-msi-audit-" + [guid]::NewGuid().ToString())
$log = Join-Path $report 'MSI-ADMIN-EXTRACT.log'
function Invoke-ComMethod($Object, [string]$Name, [object[]]$Arguments = @()) {
    $Object.GetType().InvokeMember($Name, 'InvokeMethod', $null, $Object, $Arguments)
}
function Get-MsiValue([string]$Query) {
    $view = Invoke-ComMethod $db 'OpenView' @($Query)
    try {
        $null = Invoke-ComMethod $view 'Execute' @($null)
        $record = Invoke-ComMethod $view 'Fetch'
        if ($null -eq $record) { throw "Missing MSI row: $Query" }
        $record.GetType().InvokeMember('StringData', 'GetProperty', $null, $record, @(1))
    } finally {
        $null = Invoke-ComMethod $view 'Close'
    }
}
$installer = New-Object -ComObject WindowsInstaller.Installer
$db = Invoke-ComMethod $installer 'OpenDatabase' @($msi, 0)
$name = Get-MsiValue 'SELECT `Value` FROM `Property` WHERE `Property` = ''ProductName'''
$upgrade = Get-MsiValue 'SELECT `Value` FROM `Property` WHERE `Property` = ''UpgradeCode'''
$version = Get-MsiValue 'SELECT `Value` FROM `Property` WHERE `Property` = ''ProductVersion'''
$service = Get-MsiValue 'SELECT `Target` FROM `CustomAction` WHERE `Action` = ''CreateStartService.SetParam'''
$stopService = Get-MsiValue 'SELECT `Target` FROM `CustomAction` WHERE `Action` = ''TryStopDeleteService.SetParam'''
if ($stopService -ne 'Remote') { throw "Unexpected uninstall service target: $stopService" }
$file = Get-MsiValue 'SELECT `FileName` FROM `File` WHERE `File` = ''App.exe'''
if ($name -ne 'Remote') { throw "Unexpected product name: $name" }
if ([guid]::Parse($upgrade) -eq [guid]::Empty) { throw 'Missing MSI upgrade code' }
$expectedUpgrade = python -c "import uuid; print(uuid.uuid5(uuid.NAMESPACE_OID, 'Remote.exe'))"
if ($LASTEXITCODE -ne 0 -or [guid]::Parse($upgrade) -ne [guid]::Parse($expectedUpgrade)) { throw "Unexpected upgrade code: $upgrade" }
if ($service -notmatch '^Remote;.*Remote\.exe.*--service$') { throw "Unexpected service metadata: $service" }
if (($file -split '\|')[-1] -ne 'Remote.exe') { throw "Unexpected file name: $file" }
New-Item -ItemType Directory -Path $target | Out-Null
try {
    # Administrative extraction only. This does not install a running agent
    # or intentionally enable the Windows service on a shared CI runner.
    $arguments = "/a `"$msi`" /qn TARGETDIR=`"$target`" /L*v `"$log`""
    $process = Start-Process -FilePath msiexec.exe -ArgumentList $arguments -Wait -PassThru
    if ($process.ExitCode -ne 0) { throw "Administrative extraction failed ($($process.ExitCode))" }
    $executables = @(Get-ChildItem $target -Recurse -File -Filter Remote.exe)
    if ($executables.Count -ne 1) { throw "Expected one extracted Remote.exe, got $($executables.Count)" }
    $expectedHash = (Get-FileHash $sourceExe -Algorithm SHA256).Hash
    $extractedHash = (Get-FileHash $executables[0].FullName -Algorithm SHA256).Hash
    if ($expectedHash -ne $extractedHash) { throw 'MSI extracted executable differs from build output' }
    [ordered]@{
        product = $name
        version = $version
        upgrade_code = $upgrade
        service_metadata = $service
        uninstall_service_target = $stopService
        identity_cleanup = 'NOT RUN (no active identity storage path)'
        executable = $file
        payload_sha256 = $extractedHash
        admin_extract = 'PASS'
        live_install = 'NOT RUN'
        service_start = 'NOT RUN'
        reboot = 'NOT RUN'
        uninstall = 'NOT RUN'
    } | ConvertTo-Json | Set-Content (Join-Path $report 'MSI-AUDIT.json') -Encoding utf8
} finally {
    Remove-Item -LiteralPath $target -Recurse -Force -ErrorAction SilentlyContinue
}
