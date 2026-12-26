param(
    [Parameter(Mandatory)][ValidateSet('start', 'restore', 'status', 'snap')][string]$Mode,
    [string]$Profile,                 # start only: a key of profiles.json
    [string]$Session,                 # session name, e.g. 20261130_m0_dh ; folder tests\runs\<Session>
    [double]$MinFreeGB = 20,          # minimum free commit memory before launching
    [switch]$NoDebug,                 # start: launch without -debug_mode (clean screenshots)
    [switch]$EnablePerfAccel,         # start: explicit opt-in to HOI4-Perf-Accelerator v1.1.2 (OFF by default)
    [switch]$NoPerfAccel,             # start: legacy compatibility alias (PerfAccel is OFF by default)
    [ValidateSet('observer', 'bench', 'player')][string]$PerfPreset = 'observer',
    [switch]$PerfAccelOff,            # start: switch off the accelerator the USER installed (rename version.dll) until restore;
                                      #        required for perf baselines and crash repro, optional for functional tests
    [switch]$DryRun,                  # start: do every check and write the plan, change nothing, launch nothing
    [string]$SandboxRoot              # self-test only: fake user folder, runs and backup under this folder; launches a dummy exe
)
# HOI4 test session for DH Germany Expanded. UTF-8 throughout.
# start   : refuse if hoi4 runs / a session is active / memory low; snapshot the user's config files and saves;
#           write dlc_load.json for the profile; create missing workshop .mod descriptors; launch hoi4 -debug_mode.
# snap    : copy the logs folder into the session (use before long console work; the next launch truncates logs).
# restore : refuse if hoi4 runs; copy logs; put the user's config files and saves back exactly; verify hashes;
#           then gate logs_final error.log with hoi4_log.py check -> log_check.json + one-line log_check.txt.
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
function StaleLogs($log, $notBefore) {
    # The gate must judge this launch: if the game died before opening its logs, <user>\logs still holds an
    # earlier (maybe clean) run. Copy-Item keeps LastWriteTime, so the copies in logs_final show it too.
    if ($null -eq $notBefore) { return 'session start unknown (session.json has no started)' }
    $old = @(foreach ($p in @($log, (Join-Path (Split-Path $log) 'game.log'))) {
        if (Test-Path -LiteralPath $p) {
            $t = (Get-Item -LiteralPath $p).LastWriteTime
            if ($t -lt $notBefore) { "$(Split-Path $p -Leaf) written $($t.ToString('s'))" }
        } })
    if ($old.Count) { "$($old -join ', '); session started $($notBefore.ToString('s'))" }
}
function LogCheck($log, $out, $notBefore) {
    # hoi4_log.py check writes log_check.json; the one-line verdict goes to log_check.txt and is returned.
    # Any failure becomes an ERROR verdict so the check can never break a restore.
    $PSNativeCommandUseErrorActionPreference = $false
    try {
        $py = Get-Command python, py -CommandType Application -ErrorAction SilentlyContinue | Select-Object -First 1
        $stale = if (Test-Path -LiteralPath $log) { StaleLogs $log $notBefore }
        if (-not (Test-Path -LiteralPath $log)) { $v = "ERROR log check skipped: no $log" }
        elseif ($stale) { $v = "ERROR log check skipped: logs older than session start ($stale)" }
        elseif (-not $py) { $v = 'ERROR log check skipped: python not found on PATH' }
        else {
            $pyArgs = @('-I', '-X', 'utf8', (Join-Path $PSScriptRoot 'hoi4_log.py'), 'check', $log, '--out', "$out\log_check.json")
            if ($py.Name -like 'py.*') { $pyArgs = @('-3') + $pyArgs }
            $lines = @(& $py.Source @pyArgs)
            $code = $LASTEXITCODE
            $lines | Select-Object -Skip 1 | Out-Host
            $v = if ($lines.Count) { [string]$lines[0] } else { "ERROR log check printed nothing (exit $code)" }
            if ($code -notin 0, 1 -and $v -notlike 'ERROR*') { $v = "ERROR log check exit $($code): $v" }
        }
    } catch { $v = "ERROR log check failed: $($_.Exception.Message)" }
    try { WriteText "$out\log_check.txt" "$v`r`n" } catch { $v += " (log_check.txt not written: $($_.Exception.Message))" }
    $v
}
# The accelerator the user installed: version.dll in the game root loads plugins\hoi4_perf_accel.dll.
# PerfAccelOff renames only version.dll (nothing is deleted) and restore renames it back after a hash check.
$UserAccelDll = Join-Path $Game 'version.dll'
$UserAccelOff = Join-Path $Game 'version.dll.dhge_session_off'
$UserAccelPlugin = Join-Path $Game 'plugins\hoi4_perf_accel.dll'
$UserAccelLog = Join-Path $Game 'plugins\hoi4_perf_accel.log'
function UserAccelState {
    [ordered]@{
        version_dll = (Test-Path -LiteralPath $UserAccelDll)
        renamed_off = (Test-Path -LiteralPath $UserAccelOff)
        plugin_dll  = (Test-Path -LiteralPath $UserAccelPlugin)
    }
}
function UserAccelBackOn($Out) {
    # puts version.dll back if this session renamed it; returns a report line or $null
    $rec = Join-Path $Out 'perf_accel_off.json'
    if (-not (Test-Path -LiteralPath $rec)) { return $null }
    $info = Get-Content $rec -Raw -Encoding utf8 | ConvertFrom-Json
    if (Test-Path -LiteralPath $UserAccelDll) { throw "version.dll exists again in $Game; not overwriting it. Check by hand: $UserAccelOff" }
    if (-not (Test-Path -LiteralPath $UserAccelOff)) { throw "renamed accelerator missing: $UserAccelOff" }
    if ((Sha $UserAccelOff) -ne $info.sha256) { throw "renamed accelerator changed during the session: $UserAccelOff" }
    Move-Item -LiteralPath $UserAccelOff -Destination $UserAccelDll
    if ((Sha $UserAccelDll) -ne $info.sha256) { throw 'version.dll hash mismatch after renaming it back' }
    Remove-Item -LiteralPath $rec
    'perf accelerator switched back on (version.dll renamed back, hash verified)'
}
# HOI4 keys mods by the descriptor's name=: when two *.mod files share a name the launcher keeps only one,
# so a profile can silently run without its mod (seen with a local stub named like the Workshop item).
$NameRe = '(?m)^\s*name\s*=\s*"([^"]*)"'
# Trimmed and compared with -eq (case-insensitive), like verify_standalone's strip().casefold().
function DescName($text) { $m = [regex]::Match($text, $NameRe); if ($m.Success) { $m.Groups[1].Value.Trim() } else { $null } }
# Companions declare dependencies={"<Workshop name>"}. A profile that enables the local stub instead
# (named "... (local build)") gets a local companion descriptor that depends on the stub's real name;
# the Workshop companions themselves keep the Workshop name.
$StubRel = 'mod/dhge_standalone.mod'
function StubName {
    foreach ($p in @((Join-Path $User ($StubRel -replace '/', '\')), (Join-Path $Root 'release_standalone\dhge_standalone.mod'))) {
        if (Test-Path -LiteralPath $p) { $n = DescName ([IO.File]::ReadAllText($p)); if ($n) { return $n } }
    }
    throw "cannot read name= from $StubRel or release_standalone\dhge_standalone.mod"
}
function DependOnStub($text) {
    $ws = DescName ([IO.File]::ReadAllText((Join-Path $Root 'mod\descriptor.mod')))
    if (-not $ws) { throw "cannot read the Workshop name= from $(Join-Path $Root 'mod\descriptor.mod')" }
    $stub = StubName
    if ($stub -eq $ws) { return $text }
    $quoted = [Text.RegularExpressions.MatchEvaluator] {
        param($q) if ($q.Groups[1].Value.Trim() -eq $ws) { '"' + $stub + '"' } else { $q.Value } }
    $block = [Text.RegularExpressions.MatchEvaluator] { param($b) [regex]::Replace($b.Value, '"([^"]*)"', $quoted) }
    [regex]::Replace($text, '(?m)^\s*dependencies\s*=\s*\{[^}]*\}', $block)
}
function ModNames {
    $dir = Join-Path $User 'mod'
    if (-not (Test-Path -LiteralPath $dir)) { return @() }
    # Extension test, not -Filter '*.mod': the Win32 filter also matches longer extensions such as .modx
    @(Get-ChildItem -LiteralPath $dir -File | Where-Object { $_.Extension -eq '.mod' } | ForEach-Object {
        $n = DescName ([IO.File]::ReadAllText($_.FullName))
        if ($null -ne $n) { [pscustomobject]@{ File = "mod/$($_.Name)"; Name = $n } } })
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
    $acc = UserAccelState
    "perf accel     : $(if ($acc.renamed_off) { 'OFF for a session (version.dll.dhge_session_off)' } elseif ($acc.version_dll -and $acc.plugin_dll) { 'installed (loads with the game)' } elseif ($acc.version_dll) { 'version.dll present, plugin missing' } else { 'not installed' })"
    $named = @(ModNames)
    $dups = @($named | Group-Object Name | Where-Object { $_.Count -gt 1 })
    if (-not $dups.Count) { "mod names      : no duplicates ($($named.Count) descriptors)" }
    foreach ($g in $dups) { "WARNING        : mod name '$($g.Name)' is used by $(@($g.Group | ForEach-Object File) -join ' and '); HOI4 loads only one of them" }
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

    $acc = UserAccelState
    if ($acc.renamed_off) { throw "$UserAccelOff exists from an earlier session; rename it back to version.dll by hand first." }
    if ($EnablePerfAccel -and $acc.version_dll) {
        # the old staged installer would overwrite and later uninstall the user's own copy
        throw 'the user has an accelerator installed (version.dll); it loads anyway. Drop -EnablePerfAccel.'
    }
    if ($PerfAccelOff -and $EnablePerfAccel) { throw '-PerfAccelOff and -EnablePerfAccel contradict each other.' }
    $PerfAddonInstaller = 'D:\Work\_build\dhge_optional_perf_addon\install_uninstall_perf.ps1'
    $usePerfAccel = $EnablePerfAccel -and (-not $NoPerfAccel) -and (Test-Path -LiteralPath $PerfAddonInstaller) -and (Test-Path -LiteralPath (Join-Path $Game 'hoi4.exe'))

    # descriptors the profile needs
    $plan = @(); $create = @{}
    if ($EnablePerfAccel -and (-not $NoPerfAccel) -and -not (Test-Path -LiteralPath $PerfAddonInstaller)) {
        $plan += "perf    SKIP (not staged at $PerfAddonInstaller; run python tools/build_optional_perf_addon.py)"
    }
    foreach ($m in $mods) {
        $f = Join-Path $User ($m -replace '/', '\')
        if (Test-Path $f) {
            if ($mods -contains $StubRel -and $m -ne $StubRel) {
                $have = Get-Content $f -Raw -Encoding utf8
                if ((DependOnStub $have) -cne $have) { throw "existing $f depends on the Workshop name, not the stub '$(StubName)'; remove it so the harness can create it" }
            }
            $plan += "use     $m"; continue
        }
        # Local builds bring their own stub. It lives in the user's mod folder only during the session: the launcher
        # rewrites every local stub to the name in the package's descriptor.mod, which is the Workshop item's name,
        # and the game then ignores the Workshop item.
        $stubFile = if ($P.PSObject.Properties['local_stubs']) { $P.local_stubs.$m } else { $null }
        if ($stubFile) {
            if (-not (Test-Path -LiteralPath $stubFile)) { throw "local stub not found: $stubFile (build the package first)" }
            $create[$f] = [IO.File]::ReadAllText($stubFile); $plan += "create  $m (from local stub $stubFile)"
            continue
        }
        $localDir = $null
        if ($P.PSObject.Properties['local_mods']) { $localDir = $P.local_mods.$m }
        if ($localDir) {
            $src = "$localDir/descriptor.mod"
            if (-not (Test-Path $src)) { throw "local companion descriptor not found: $src (run python tools/build_companion_submods.py)" }
            $text = (Get-Content $src -Raw -Encoding utf8).TrimEnd() + "`npath=`"$localDir`"`n"
            $dep = ''
            if ($mods -contains $StubRel) {
                $new = DependOnStub $text
                if ($new -cne $text) { $text = $new; $dep = "; dependency -> '$(StubName)'" }
            }
            $create[$f] = $text; $plan += "create  $m (from local $localDir$dep)"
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
    # every descriptor the profile enables must have a name no other *.mod in the folder uses
    $named = @(ModNames)
    $enabled = @(foreach ($m in $mods) {
        $f = Join-Path $User ($m -replace '/', '\')
        $n = if ($create.ContainsKey($f)) { DescName $create[$f] } elseif (Test-Path -LiteralPath $f) { DescName ([IO.File]::ReadAllText($f)) } else { $null }
        if ($null -ne $n) { [pscustomobject]@{ File = $m; Name = $n } }
    })
    $all = @($named) + @($enabled | Where-Object { $named.File -notcontains $_.File })
    foreach ($e in $enabled) {
        $clash = @($all | Where-Object { $_.Name -eq $e.Name -and $_.File -ne $e.File })
        if ($clash.Count) {
            throw ("duplicate mod name '{0}': {1} (enabled by profile {2}) and {3} share it; HOI4 keys mods by name and loads only one of them. Rename one or move it out of {4} first." -f
                $e.Name, $e.File, $Profile, (@($clash | ForEach-Object File) -join ', '), (Join-Path $User 'mod'))
        }
    }
    if ($usePerfAccel) { $plan += "perf    install HOI4-Perf-Accelerator ($PerfPreset preset) -> $Game" }
    elseif ($EnablePerfAccel -and (-not $NoPerfAccel)) { $plan += "perf    skipped (installer or hoi4.exe absent in target GameDir)" }
    if ($PerfAccelOff -and $acc.version_dll) { $plan += "perf    OFF for this session (rename $UserAccelDll -> version.dll.dhge_session_off)" }
    elseif ($PerfAccelOff) { $plan += 'perf    OFF requested; not installed, nothing to do' }
    elseif ($acc.version_dll -and $acc.plugin_dll) { $plan += 'perf    ON (user-installed accelerator loads; fine for functional tests, not for perf baselines or crash repro)' }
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
    $accelMode = 'not_installed'
    if ($PerfAccelOff -and $acc.version_dll) {
        $accSha = Sha $UserAccelDll
        Move-Item -LiteralPath $UserAccelDll -Destination $UserAccelOff
        [ordered]@{ renamed_from = $UserAccelDll; renamed_to = $UserAccelOff; sha256 = $accSha } |
            ConvertTo-Json | ForEach-Object { WriteText "$Out\perf_accel_off.json" $_ }
        $accelMode = 'off_for_session'
    } elseif ($acc.version_dll -and $acc.plugin_dll) { $accelMode = 'on_user_installed' }
    elseif ($usePerfAccel) { $accelMode = 'on_staged_by_harness' }
    WriteText "$User\dlc_load.json" $newDlc
    WriteText $Active $Session
    [ordered]@{ session = $Session; profile = $Profile; mods = $mods; started = (Get-Date).ToString('s'); free_commit_gb = $free; perf_accel = $accelMode } |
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
    # the user's accelerator first, so a later failure cannot leave it switched off
    $accelBack = UserAccelBackOn $Out
    # Copy-Item puts the logs into logs_final\logs when logs_final already exists
    $finalLogs = if (Test-Path -LiteralPath "$Out\logs_final") { "$Out\logs_final\logs" } else { "$Out\logs_final" }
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
            elseif ((Test-Path $f) -and (Split-Path $f -Leaf) -notlike 'ugc_*') {
                New-Item -ItemType Directory -Force "$Out\changed_mod_files" | Out-Null
                Move-Item -LiteralPath $f -Destination "$Out\changed_mod_files" -Force
                $report += "moved out descriptor $f (rewritten since the session created it)"
            }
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
    if ($accelBack) { $report += $accelBack }
    # record whether the user's accelerator actually loaded during the session (its log is rewritten at each launch)
    $sessionStart = $null
    try { $sessionStart = [datetime]((Get-Content "$Out\session.json" -Raw -Encoding utf8 | ConvertFrom-Json).started) } catch { }
    if ((Test-Path -LiteralPath $UserAccelLog) -and $sessionStart -and (Get-Item -LiteralPath $UserAccelLog).LastWriteTime -ge $sessionStart) {
        Copy-Item -LiteralPath $UserAccelLog -Destination "$Out\perf_accel_session.log" -Force
        $report += 'perf accelerator LOADED during this session (log copied to perf_accel_session.log)'
    } elseif (-not (Test-Path "$Out\perf_accel_staged.json")) {
        $report += 'perf accelerator not loaded during this session'
    }
    if (-not $report) { $report = @('no saves or descriptors changed; 5 config files restored and hash-verified') }
    $report | Set-Content "$Out\restore_report.txt" -Encoding utf8
    Remove-Item -LiteralPath $Active
    "restored session $Session"
    $report
    # startup-log gate; runs after the user's files are back, and never fails the restore itself
    "log check: $(LogCheck "$finalLogs\error.log" $Out $sessionStart)"
}
}
