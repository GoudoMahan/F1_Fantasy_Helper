[CmdletBinding(SupportsShouldProcess = $true, ConfirmImpact = "Medium")]
param(
    [ValidateSet(2026)]
    [int]$Season = 2026
)

$ErrorActionPreference = "Stop"
$TaskName = "F1FantasyHelper-Season-2026"

if ($PSCmdlet.ShouldProcess($TaskName, "unregister the scheduled season cycle")) {
    Unregister-ScheduledTask -TaskName $TaskName -Confirm:$false -ErrorAction SilentlyContinue
    Write-Host "Removed scheduled task $TaskName if it existed."
}
