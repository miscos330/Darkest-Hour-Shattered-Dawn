param(
    [Parameter(Mandatory)][ValidateSet('start', 'restore', 'status', 'snap')][string]$Mode,
    [string]$Profile,                 # start only: a key of profiles.json
    [string]$Session,                 # session name, e.g. 20261130_m0_dh ; folder tests\runs\<Session>
    [double]$MinFreeGB = 20,          # minimum free commit memory before launching
    [switch]$NoDebug,                 # start: launch without -debug_mode (clean screenshots)
    [switch]$EnablePerfAccel,         # start: explicit opt-in to HOI4-Perf-Accelerator v1.1.2 (OFF by default)
    [switch]$NoPerfAccel,             # start: legacy compatibility alias (PerfAccel is OFF by default)
    [ValidateSet('observer', 'bench', 'player')][string]$PerfPreset = 'observer',
    [switch]$DryRun,                  # start: do every check and write the plan, change nothing, launch nothing
    [string]$SandboxRoot              # self-test only: fake user folder, runs and backup under this folder; launches a dummy exe
)
# HOI4 test session for DH Germany Expanded. UTF-8 throughout.
# start   : refuse if hoi4 runs / a session is active / memory low; snapshot the user's config files and saves;
#           write dlc_load.json for the profile; create missing workshop .mod descriptors; launch hoi4 -debug_mode.
# snap    : copy the logs folder into the session (use before long console work; the next launch truncates logs).
# restore : refuse if hoi4 runs; copy logs; put the user's config files and saves back exactly; verify hashes.
# status  : print the active session, hoi4 processes, free memory, and whether user files match the snapshot.
$ErrorActionPreference = 'Stop'
[Console]::OutputEncoding = [Text.UTF8Encoding]::new($false)
$Utf8 = [Text.UTF8Encoding]::new($false)

$User    = Join-Path ([Environment]::GetFolderPath('MyDocuments')) 'Paradox Interactive\Hearts of Iron IV'
$Game    = 'D:\SteamLibrary\steamapps\common\Hearts of Iron IV'
$Root    = Split-Path (Split-Path $PSScriptRoot)            # D:\Dev\DH-Germany-Expanded
$Runs    = Join-Path $Root 'tests\runs'
$Active  = Join-Path $Runs 'ACTIVE_SESSION.txt'
$Cache   = Join-Path $Runs '_savecache'                    # saves stored once by SHA-256
$Orig    = Join-Path $HOME '.claude\change-records\20261130-hoi4-dh-test-sandbox\original'
$Cfg     = @('dlc_load.json', 'continue_game.json', 'settings.txt', 'pdx_settings.txt', 'gameplaysettings.txt')
$Exe     = "$Game\hoi4.exe"
if ($SandboxRoot) {
    $User = "$SandboxRoot\user"; $Runs = "$SandboxRoot\runs"; $Active = "$Runs\ACTIVE_SESSION.txt"
    $Cache = "$Runs\_savecache"; $Orig = "$SandboxRoot\original"; $Exe = "$env:SystemRoot\System32\whoami.exe"; $Game = $SandboxRoot
}
$Saves   = Join-Path $User 'save games'

function Sha($p) { (Get-FileHash -Algorithm SHA256 -LiteralPath $p).Hash }
function FreeGB { [math]::Round((Get-CimInstance Win32_OperatingSystem).FreeVirtualMemory / 1MB, 1) }
function Hoi4Procs { @(Get-Process hoi4 -ErrorAction SilentlyContinue) }
function WriteText($p, $s) { [IO.File]::WriteAllText($p, $s, $Utf8) }
function SaveList {
    @(Get-ChildItem -LiteralPath $Saves -File | ForEach-Object {
        [pscustomobject]@{ Name = $_.Name; Length = $_.Length; LastWriteUtc = $_.LastWriteTimeUtc.ToString('o'); Sha = (Sha $_.FullName) } })
}
function SessionDir {
    if (-not $Session) {
        if (-not (Test-Path $Active)) { throw 'no -Session given and no active session' }
        $script:Session = (Get-Content $Active -Raw).Trim()
    }
    Join-Path $Runs $Session
}

switch ($Mode) {
'status' {
    "active session : $(if (Test-Path $Active) { (Get-Content $Active -Raw).Trim() } else { '(none)' })"
    "hoi4 processes : $((Hoi4Procs | ForEach-Object { "$($_.Id) $([math]::Round($_.WorkingSet64/1GB,1))GB" }) -join ', ')"
    "free commit GB : $(FreeGB)"
    if (Test-Path $Active) {
        $Out = SessionDir
        foreach ($n in $Cfg) {
            $b = Join-Path $Out "before\$n"
            if (Test-Path $b) { "{0,-22} {1}" -f $n, $(if ((Sha "$User\$n") -eq (Sha $b)) { 'same as snapshot' } else { 'CHANGED (test value)' }) }
        }
    }
}

'start' {
    if (-not $Profile -or -not $Session) { throw 'start needs -Profile and -Session' }
    $P = Get-Content (Join-Path $PSScriptRoot 'profiles.json') -Raw -Encoding utf8 | ConvertFrom-Json
    $mods = @($P.profiles.$Profile)
    if (-not $mods.Count) { throw "unknown profile '$Profile'" }
    if (Hoi4Procs) { throw 'hoi4 is running; close it first.' }
    if (Test-Path $Active) { throw "a session is still active: $((Get-Content $Active -Raw).Trim()) - restore it first." }
    $free = FreeGB
    if ($free -lt $MinFreeGB) { throw "free commit memory $free GB < $MinFreeGB GB; not starting." }
    $Out = Join-Path $Runs $Session
    if (Test-Path $Out) { throw "session folder exists: $Out" }

    $PerfAddonInstaller = 'D:\Work\_build\dhge_optional_perf_addon\install_uninstall_perf.ps1'
    $usePerfAccel = $EnablePerfAccel -and (-not $NoPerfAccel) -and (Test-Path -LiteralPath $PerfAddonInstaller) -and (Test-Path -LiteralPath (Join-Path $Game 'hoi4.exe'))

    # descriptors the profile needs
    $plan = @(); $create = @{}
    if ($EnablePerfAccel -and (-not $NoPerfAccel) -and -not (Test-Path -LiteralPath $PerfAddonInstaller)) {
        $plan += "perf    SKIP (not staged at $PerfAddonInstaller; run python tools/build_optional_perf_addon.py)"
    }
    foreach ($m in $mods) {
        $f = Join-Path $User ($m -replace '/', '\')
        if (Test-Path $f) { $plan += "use     $m"; continue }
        $localDir = $null
        if ($P.PSObject.Properties['local_mods']) { $localDir = $P.local_mods.$m }
        if ($localDir) {
            $src = "$localDir/descriptor.mod"
            if (-not (Test-Path $src)) { throw "local companion descriptor not found: $src (run python tools/build_companion_submods.py)" }
            $text = (Get-Content $src -Raw -Encoding utf8).TrimEnd() + "`npath=`"$localDir`"`n"
            $create[$f] = $text; $plan += "create  $m (from local $localDir)"
            continue
        }
        $id = $P.workshop_mods.$m
        if (-not $id) { throw "descriptor missing and not a workshop/local mod: $f (local dev/probe mods must exist first)" }
        $src = "$($P.workshop)/$id/descriptor.mod"
        if (-not (Test-Path $src)) { throw "workshop descriptor not found: $src" }
        $text = (Get-Content $src -Raw -Encoding utf8).TrimEnd() + "`npath=`"$($P.workshop)/$id`"`n"
        if ($text -notmatch 'remote_file_id') { $text += "remote_file_id=`"$id`"`n" }
        $create[$f] = $text; $plan += "create  $m (from workshop $id)"
    }
    if ($usePerfAccel) { $plan += "perf    install HOI4-Perf-Accelerator ($PerfPreset preset) -> $Game" }
    elseif ($EnablePerfAccel -and (-not $NoPerfAccel)) { $plan += "perf    skipped (installer or hoi4.exe absent in target GameDir)" }
    $dlc = Get-Content "$User\dlc_load.json" -Raw -Encoding utf8 | ConvertFrom-Json
    $newDlc = [ordered]@{ enabled_mods = $mods; disabled_dlcs = @($dlc.disabled_dlcs) } | ConvertTo-Json -Depth 3
    $plan += "dlc_load.json -> $($mods -join ', ')"
    $plan += "launch  $Exe -gdpr-compliant$(if ($NoDebug) { '' } else { ' -debug_mode' })"
    if ($DryRun) { "DRY RUN (nothing changed). free commit $free GB"; $plan; return }

    New-Item -ItemType Directory -Force "$Out\before", $Cache | Out-Null
    # one durable copy of the user's state as first seen by this harness
    if (-not (Test-Path $Orig)) {
        New-Item -ItemType Directory -Force $Orig | Out-Null
        foreach ($n in $Cfg) { Copy-Item -LiteralPath "$User\$n" -Destination $Orig }
        ConvertTo-Json -InputObject @(SaveList) | ForEach-Object { WriteText "$Orig\savegames.json" $_ }
    }
    foreach ($n in $Cfg) { Copy-Item -LiteralPath "$User\$n" -Destination "$Out\before" }
    $list = SaveList
    foreach ($s in $list) {
        $c = Join-Path $Cache "$($s.Sha).hoi4"
        if (-not (Test-Path $c)) { Copy-Item -LiteralPath (Join-Path $Saves $s.Name) -Destination $c }
    }
    ConvertTo-Json -InputObject @($list) | ForEach-Object { WriteText "$Out\before\savegames.json" $_ }
    $Cfg | ForEach-Object { "{0}  {1}" -f (Sha "$Out\before\$_"), $_ } | Set-Content "$Out\before\hashes.txt" -Encoding utf8

    $created = @()
    foreach ($f in $create.Keys) { WriteText $f $create[$f]; $created += "$(Sha $f)  $f" }
    $created | Set-Content "$Out\created_mod_files.txt" -Encoding utf8
    if ($usePerfAccel) {
        $perfArgs = @{ Action = 'install'; NonInteractive = $true; GameDir = $Game }
        if ($PerfPreset -eq 'observer') { $perfArgs['ObserverIni'] = $true }
        elseif ($PerfPreset -eq 'bench') { $perfArgs['BenchIni'] = $true }
        if ($SandboxRoot) { $perfArgs['SkipProcessCheck'] = $true }
        & $PerfAddonInstaller @perfArgs | Out-Host
        if ($LASTEXITCODE -ne 0) { throw "Perf accelerator install failed (exit $LASTEXITCODE)" }
        [ordered]@{ installer = $PerfAddonInstaller; preset = $PerfPreset; game_dir = $Game } |
            ConvertTo-Json | ForEach-Object { WriteText "$Out\perf_accel_staged.json" $_ }
    }
    WriteText "$User\dlc_load.json" $newDlc
    WriteText $Active $Session
    [ordered]@{ session = $Session; profile = $Profile; mods = $mods; started = (Get-Date).ToString('s'); free_commit_gb = $free } |
        ConvertTo-Json | ForEach-Object { WriteText "$Out\session.json" $_ }
    $launchArgs = @('-gdpr-compliant') + $(if ($NoDebug) { @() } else { @('-debug_mode') })
    $proc = Start-Process $Exe -ArgumentList $launchArgs -WorkingDirectory $Game -PassThru -WindowStyle $(if ($SandboxRoot) { 'Hidden' } else { 'Normal' })
    "started session $Session (profile $Profile, pid $($proc.Id), free commit $free GB)"
    $plan
}

'snap' {
    $Out = SessionDir
    $d = Join-Path $Out ("logs_snap_{0:yyyyMMdd_HHmmss}" -f (Get-Date))
    Copy-Item -LiteralPath "$User\logs" -Destination $d -Recurse
    "logs copied -> $d"
}

'restore' {
    $Out = SessionDir
    if (Hoi4Procs) { throw 'hoi4 is still running; quit the game normally first.' }
    if (-not (Test-Path "$Out\before")) { throw "no snapshot in $Out" }
    Copy-Item -LiteralPath "$User\logs" -Destination "$Out\logs_final" -Recurse -Force
    foreach ($n in $Cfg) {
        Copy-Item -LiteralPath "$Out\before\$n" -Destination "$User\$n" -Force
        (Get-Item -LiteralPath "$User\$n").IsReadOnly = $false
        if ((Sha "$User\$n") -ne (Sha "$Out\before\$n")) { throw "restore hash mismatch: $n" }
    }
    # saves: move what the test created or changed, put the user's versions back
    $beforeJson = Get-Content "$Out\before\savegames.json" -Raw -Encoding utf8
    $before = @()
    if (-not [string]::IsNullOrWhiteSpace($beforeJson)) {
        $rawBefore = $beforeJson | ConvertFrom-Json
        if ($null -ne $rawBefore) {
            if ($rawBefore -is [System.Array]) { $before = $rawBefore } else { $before = @($rawBefore) }
        }
    }
    $moved = Join-Path $Out 'moved_saves'; $report = @()
    foreach ($f in Get-ChildItem -LiteralPath $Saves -File) {
        $b = $before | Where-Object Name -eq $f.Name
        if ($b -and (Sha $f.FullName) -eq $b.Sha) { continue }
        New-Item -ItemType Directory -Force $moved | Out-Null
        Move-Item -LiteralPath $f.FullName -Destination $moved
        $report += $(if ($b) { "changed $($f.Name) (test copy moved out)" } else { "new     $($f.Name) (moved out)" })
    }
    foreach ($b in $before) {
        $p = Join-Path $Saves $b.Name
        if (Test-Path -LiteralPath $p) { continue }
        Copy-Item -LiteralPath (Join-Path $Cache "$($b.Sha).hoi4") -Destination $p
        # pwsh 7 ConvertFrom-Json already turns the ISO string into a DateTime; Parse() on that would drop the zone
        $t = $b.LastWriteUtc
        if ($t -isnot [datetime]) { $t = [datetime]::Parse($t, $null, [Globalization.DateTimeStyles]::RoundtripKind) }
        (Get-Item -LiteralPath $p).LastWriteTimeUtc = $t.ToUniversalTime()
        if ((Sha $p) -ne $b.Sha) { throw "save restore hash mismatch: $($b.Name)" }
        $report += "restored $($b.Name)"
    }
    # descriptors this session created: remove only if untouched since
    if (Test-Path "$Out\created_mod_files.txt") {
        foreach ($line in Get-Content "$Out\created_mod_files.txt" -Encoding utf8) {
            if (-not $line.Trim()) { continue }
            $h, $f = $line -split '  ', 2
            if ((Test-Path $f) -and (Sha $f) -eq $h) { Remove-Item -LiteralPath $f; $report += "removed descriptor $f" }
            elseif (Test-Path $f) { $report += "KEPT descriptor $f (changed since the session created it)" }
        }
    }
    # perf accelerator: archive telemetry logs and uninstall cleanly if staged by this session
    if (Test-Path "$Out\perf_accel_staged.json") {
        $perfInfo = Get-Content "$Out\perf_accel_staged.json" -Raw -Encoding utf8 | ConvertFrom-Json
        $perfLogDir = Join-Path $perfInfo.game_dir 'plugins'
        foreach ($pf in @('hoi4_perf_accel.log', 'hoi4_perf_accel_summary.txt', 'hoi4_perf_accel_days.csv')) {
            $sp = Join-Path $perfLogDir $pf
            if (Test-Path -LiteralPath $sp) {
                Copy-Item -LiteralPath $sp -Destination "$Out\logs_final\$pf" -Force
                Remove-Item -LiteralPath $sp -Force -ErrorAction SilentlyContinue
            }
        }
        $unArgs = @{ Action = 'uninstall'; NonInteractive = $true; GameDir = $perfInfo.game_dir }
        if ($SandboxRoot) { $unArgs['SkipProcessCheck'] = $true }
        & $perfInfo.installer @unArgs | Out-Host
        if ($LASTEXITCODE -ne 0) { throw "Perf accelerator uninstall failed (exit $LASTEXITCODE)" }
        $report += "uninstalled HOI4-Perf-Accelerator ($($perfInfo.preset)) and archived perf logs"
    }
    if (-not $report) { $report = @('no saves or descriptors changed; 5 config files restored and hash-verified') }
    $report | Set-Content "$Out\restore_report.txt" -Encoding utf8
    Remove-Item -LiteralPath $Active
    "restored session $Session"
    $report
}
}
