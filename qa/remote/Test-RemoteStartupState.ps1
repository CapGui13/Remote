$ErrorActionPreference = 'Stop'
. (Join-Path $PSScriptRoot 'RemoteStartupState.ps1')
$cases = @(
    @{ Present = $false; State = ''; StartMode = ''; Expected = 'NOT INSTALLED' },
    @{ Present = $true; State = 'Running'; StartMode = 'Manual'; Expected = 'NOT AUTOMATIC' },
    @{ Present = $true; State = 'Stopped'; StartMode = 'Disabled'; Expected = 'NOT AUTOMATIC' },
    @{ Present = $true; State = 'Stopped'; StartMode = 'Auto'; Expected = 'AUTOMATIC BUT NOT RUNNING' },
    @{ Present = $true; State = 'Start Pending'; StartMode = 'Auto'; Expected = 'AUTOMATIC BUT NOT RUNNING' },
    @{ Present = $true; State = 'Running'; StartMode = 'Auto'; Expected = 'AUTOMATIC AND RUNNING' }
)
foreach ($case in $cases) {
    $actual = Get-RemoteStartupState -Present $case.Present -State $case.State -StartMode $case.StartMode
    if ($actual -ne $case.Expected) { throw "Expected $($case.Expected), got $actual" }
}
Write-Output '6 startup state tests passed'

# All eight combinations of observed installation metadata, without touching any service.
$footprintCases = @(
    @{ S=$false; E=$false; L=$false; Expected='NO INSTALLATION FOOTPRINT' },
    @{ S=$false; E=$true;  L=$false; Expected='FILE WITHOUT SERVICE' },
    @{ S=$true;  E=$false; L=$false; Expected='SERVICE WITHOUT EXPECTED FILE' },
    @{ S=$true;  E=$true;  L=$false; Expected='FOOTPRINT PRESENT - LIVE VALIDATION REQUIRED' },
    @{ S=$false; E=$false; L=$true;  Expected='COHABITATION REVIEW REQUIRED' },
    @{ S=$false; E=$true;  L=$true;  Expected='COHABITATION REVIEW REQUIRED' },
    @{ S=$true;  E=$false; L=$true;  Expected='COHABITATION REVIEW REQUIRED' },
    @{ S=$true;  E=$true;  L=$true;  Expected='COHABITATION REVIEW REQUIRED' }
)
foreach ($case in $footprintCases) {
    $actual = Get-RemoteInstallationAssessment -ServicePresent $case.S -ExecutablePresent $case.E -LegacyPresent $case.L
    if ($actual -cne $case.Expected) { throw "Expected $($case.Expected), got $actual" }
}
Write-Output '8 installation footprint tests passed'

# Exhaust all combinations of legacy markers, without querying the host.
foreach ($s in @($false, $true)) {
    foreach ($e in @($false, $true)) {
        foreach ($r in @($false, $true)) {
            $actual = Get-RustDeskFootprintPresent -ServicePresent $s -ExecutablePresent $e -RegistryPresent $r
            if ($actual -ne ($s -or $e -or $r)) { throw 'Incorrect RustDesk footprint classification' }
            $assessment = Get-RemoteInstallationAssessment -ServicePresent $false -ExecutablePresent $false -LegacyPresent $actual
            $expected = if ($s -or $e -or $r) { 'COHABITATION REVIEW REQUIRED' } else { 'NO INSTALLATION FOOTPRINT' }
            if ($assessment -cne $expected) { throw 'Incorrect cohabitation assessment' }
        }
    }
}
Write-Output '8 additional legacy footprint cases passed'
