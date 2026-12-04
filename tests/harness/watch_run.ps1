param([int]$Minutes = 15, [int]$StartLine = 0, [Parameter(Mandatory)][string]$Out)
# Sample HOI4 health every 60 s for $Minutes: alive/responding, working set, error.log lines since $StartLine, DHGE mentions, new crash dumps.
$L = Join-Path $env:USERPROFILE 'Documents\Paradox Interactive\Hearts of Iron IV\logs\error.log'
$C = Join-Path $env:USERPROFILE 'Documents\Paradox Interactive\Hearts of Iron IV\crashes'
$t0 = Get-Date
$dumps0 = @(Get-ChildItem $C -ErrorAction SilentlyContinue).Count
while (((Get-Date) - $t0).TotalMinutes -lt $Minutes) {
    $p = Get-Process hoi4 -ErrorAction SilentlyContinue
    $lines = @(Get-Content $L -Encoding utf8 -ErrorAction SilentlyContinue)
    $new = if ($lines.Count -gt $StartLine) { $lines[$StartLine..($lines.Count - 1)] } else { @() }
    $dh = @($new | Where-Object { $_ -match '(?i)dhge' }).Count
    $dumps = @(Get-ChildItem $C -ErrorAction SilentlyContinue).Count
    $row = '{0:HH:mm:ss} alive={1} resp={2} wsMB={3} errLines={4} newSinceStart={5} dhge={6} dumpsNew={7}' -f (Get-Date), [bool]$p, $(if ($p) { $p.Responding } else { '-' }), $(if ($p) { [int]($p.WorkingSet64 / 1MB) } else { 0 }), $lines.Count, $new.Count, $dh, ($dumps - $dumps0)
    Add-Content -Path $Out -Value $row -Encoding utf8
    if (-not $p) { break }
    Start-Sleep 60
}
Get-Content $Out -Tail 3
