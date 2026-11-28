# Pure classifier: no service or network modifications.
function Get-RemoteStartupState {
    param([bool]$Present, [string]$State, [string]$StartMode)
    if (-not $Present) { return 'NOT INSTALLED' }
    if ($StartMode -ne 'Auto') { return 'NOT AUTOMATIC' }
    if ($State -ne 'Running') { return 'AUTOMATIC BUT NOT RUNNING' }
    return 'AUTOMATIC AND RUNNING'
}
