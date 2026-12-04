param([string]$Until = '1939.10.01', [int]$MaxMinutes = 60, [Parameter(Mandatory)][string]$Out)
# Wait until game.log shows a game date >= $Until, HOI4 exits, or $MaxMinutes pass. Writes a health row each minute to $Out.
$G = Join-Path $env:USERPROFILE 'Documents\Paradox Interactive\Hearts of Iron IV\logs\game.log'
$C = Join-Path $env:USERPROFILE 'Documents\Paradox Interactive\Hearts of Iron IV\crashes'
$dumps0 = @(Get-ChildItem $C -ErrorAction SilentlyContinue).Count
$t0 = Get-Date
while ($true) {
    $p = Get-Process hoi4 -ErrorAction SilentlyContinue
    $last = (Get-Content $G -Tail 40 -Encoding utf8 -ErrorAction SilentlyContinue | Select-String -Pattern '\]\[(\d{4}\.\d{2}\.\d{2})' -AllMatches | ForEach-Object { $_.Matches } | ForEach-Object { $_.Groups[1].Value } | Sort-Object | Select-Object -Last 1)
    $dumps = @(Get-ChildItem $C -ErrorAction SilentlyContinue).Count
    $row = '{0:HH:mm:ss} alive={1} resp={2} wsMB={3} gameDate={4} dumpsNew={5}' -f (Get-Date), [bool]$p, $(if ($p) { $p.Responding } else { '-' }), $(if ($p) { [int]($p.WorkingSet64 / 1MB) } else { 0 }), $last, ($dumps - $dumps0)
    Add-Content -Path $Out -Value $row -Encoding utf8
    if (-not $p) { 'EXIT: hoi4 not running'; break }
    if ($last -and $last -ge $Until) { "EXIT: reached $last"; break }
    if (((Get-Date) - $t0).TotalMinutes -ge $MaxMinutes) { 'EXIT: timeout'; break }
    Start-Sleep 60
}
Get-Content $Out -Tail 3
