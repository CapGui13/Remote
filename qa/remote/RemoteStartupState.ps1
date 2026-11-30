# Pure classifier: no service or network modifications.
function Get-RemoteStartupState {
    param([bool]$Present, [string]$State, [string]$StartMode)
    if (-not $Present) { return 'NOT INSTALLED' }
    if ($StartMode -ne 'Auto') { return 'NOT AUTOMATIC' }
    if ($State -ne 'Running') { return 'AUTOMATIC BUT NOT RUNNING' }
    return 'AUTOMATIC AND RUNNING'
}

# Installation footprint assessment only. Never infers that a session is authorized or usable.
function Get-RemoteInstallationAssessment {
    param([bool]$ServicePresent, [bool]$ExecutablePresent, [bool]$LegacyPresent)
    if ($LegacyPresent) { return 'COHABITATION REVIEW REQUIRED' }
    if ($ServicePresent -and -not $ExecutablePresent) { return 'SERVICE WITHOUT EXPECTED FILE' }
    if ($ExecutablePresent -and -not $ServicePresent) { return 'FILE WITHOUT SERVICE' }
    if (-not $ServicePresent -and -not $ExecutablePresent) { return 'NO INSTALLATION FOOTPRINT' }
    return 'FOOTPRINT PRESENT - LIVE VALIDATION REQUIRED'
}
