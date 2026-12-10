#!/usr/bin/env python3
"""Build the optional HOI4 Performance Accelerator companion Workshop stage.

Stages a clean, standalone, SHA-256-verified optional companion package outside
the main mod repository (default: <DHGE_WORK_DIR>/_build/dhge_optional_perf_addon) from
the locally subscribed MIT-licensed HOI4-Perf-Accelerator release archive
(Steam Workshop ID 3851878014 / https://github.com/nsYW/HOI4-Perf-Accelerator).

Never modifies mod/ or release_standalone/ so main Workshop item 3849924516 stays
100% pure script and assets with zero native DLLs or batch scripts.
"""

from __future__ import annotations

import argparse
import datetime as _dt
import hashlib
import json
import re
import sys
import zipfile
from pathlib import Path

_TOOLS_DIR = Path(__file__).resolve().parent
if str(_TOOLS_DIR) not in sys.path:
    sys.path.insert(0, str(_TOOLS_DIR))
from _paths import DEFAULT_PERF_ADDON_ZIP, DEFAULT_WORK_BUILD_DIR  # noqa: E402

DEFAULT_ZIP = DEFAULT_PERF_ADDON_ZIP
DEFAULT_STAGE = DEFAULT_WORK_BUILD_DIR / "dhge_optional_perf_addon"
UPSTREAM_REPO = "https://github.com/nsYW/HOI4-Perf-Accelerator"
WORKSHOP_ID = "3851878014"

EXPECTED_ARCHIVE_MEMBERS: dict[str, tuple[int, str]] = {
    "version.dll": (
        140288,
        "8a450eee6cc76a43848689f18a22abfdfccc53d0bd2f5aa7cfe6e2122e1784f0",
    ),
    "plugins/hoi4_perf_accel.dll": (
        3023872,
        "19642534c9133d0d65a3f029a6f95aaadf8c22f8d5c7e733357d13792a1afe0c",
    ),
    "plugins/hoi4_perf_accel.ini": (
        10097,
        "f38e78875202fde1209a165c3d1288b86237e4e2fed39b0413ea430e77870065",
    ),
    "安装方法.txt": (
        2263,
        "6d7fca1342c1df819d727fc786b7fd99bfc58b3a51190a4ad93164c7b391e730",
    ),
}

MIT_LICENSE_TEXT = """MIT License

Copyright (c) 2026 nsYW (HOI4-Perf-Accelerator: https://github.com/nsYW/HOI4-Perf-Accelerator)

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE.
"""

DESCRIPTOR_MOD = """version="1.1.2"
name="Darkest Hour: Shattered Dawn - Optional Perf Accelerator"
tags={
\t"Utilities"
\t"Fixes"
}
supported_version="1.20.*"
"""

BAT_LAUNCHER = """@echo off
chcp 65001 >nul
setlocal
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0install_uninstall_perf.ps1" %*
set "RC=%ERRORLEVEL%"
if %RC% NEQ 0 (
  echo.
  echo [FAILED] Installer exited with code %RC%.
  pause
) else (
  echo.
  pause
)
exit /b %RC%
"""

PS1_INSTALLER = r'''#requires -Version 5.1
<#
.SYNOPSIS
  Transparent installer / uninstaller for the Optional HOI4 Performance Accelerator
  companion package (MIT-licensed, upstream: https://github.com/nsYW/HOI4-Perf-Accelerator).

.DESCRIPTION
  - Verifies exact SHA-256 of every payload file before copying.
  - Refuses to modify files while hoi4.exe is running (unless -SkipProcessCheck for isolated tests).
  - Never overwrites an existing third-party version.dll; when another version.dll is detected,
    installs only plugins\hoi4_perf_accel.dll and plugins\hoi4_perf_accel.ini.
  - Creates backups and writes dhge_perf_install_receipt.json for clean 1-click uninstall.
#>
[CmdletBinding()]
param(
    [ValidateSet("install", "uninstall", "status")]
    [string]$Action,

    [string]$GameDir,

    [switch]$BenchIni,

    [switch]$ObserverIni,

    [switch]$DryRun,

    [switch]$SkipProcessCheck,

    [switch]$NonInteractive
)

$ErrorActionPreference = "Stop"

$ScriptRoot = Split-Path -Parent $MyInvocation.MyCommand.Path
$PayloadDir = Join-Path $ScriptRoot "payload"
$ManifestPath = Join-Path $PayloadDir "manifest_sha256.json"

function Get-FileSha256Lower {
    param([Parameter(Mandatory=$true)][string]$Path)
    $sha = [System.Security.Cryptography.SHA256]::Create()
    $fs = [System.IO.File]::OpenRead($Path)
    try {
        $bytes = $sha.ComputeHash($fs)
        return ([System.BitConverter]::ToString($bytes) -replace "-", "").ToLowerInvariant()
    }
    finally {
        $fs.Dispose()
        $sha.Dispose()
    }
}

function Resolve-SteamHoi4Dir {
    $candidates = New-Object System.Collections.Generic.List[string]

    foreach ($regPath in @(
        "HKCU:\Software\Valve\Steam",
        "HKLM:\SOFTWARE\WOW6432Node\Valve\Steam",
        "HKLM:\SOFTWARE\Valve\Steam"
    )) {
        if (Test-Path $regPath) {
            $props = Get-ItemProperty -Path $regPath -ErrorAction SilentlyContinue
            foreach ($propName in @("SteamPath", "InstallPath")) {
                $val = $props.$propName
                if ($val) {
                    $norm = $val.Replace("/", "\")
                    if (-not $candidates.Contains($norm)) { $candidates.Add($norm) }
                }
            }
        }
    }

    foreach ($fallbackRoot in @("C:\Program Files (x86)\Steam", "C:\Program Files\Steam", "D:\Steam", "D:\SteamLibrary", "E:\SteamLibrary")) {
        if ((Test-Path $fallbackRoot) -and (-not $candidates.Contains($fallbackRoot))) {
            $candidates.Add($fallbackRoot)
        }
    }

    $libDirs = New-Object System.Collections.Generic.List[string]
    foreach ($root in $candidates) {
        if (-not $libDirs.Contains($root)) { $libDirs.Add($root) }
        $vdf = Join-Path $root "steamapps\libraryfolders.vdf"
        if (Test-Path $vdf) {
            $lines = Get-Content -Path $vdf -Encoding UTF8 -ErrorAction SilentlyContinue
            foreach ($ln in $lines) {
                if ($ln -match '"path"\s+"([^"]+)"') {
                    $p = $Matches[1].Replace("\\", "\")
                    if (-not $libDirs.Contains($p)) { $libDirs.Add($p) }
                }
            }
        }
    }

    foreach ($lib in $libDirs) {
        $hoiDir = Join-Path $lib "steamapps\common\Hearts of Iron IV"
        if (Test-Path (Join-Path $hoiDir "hoi4.exe")) {
            return $hoiDir
        }
        $direct = Join-Path $lib "Hearts of Iron IV"
        if (Test-Path (Join-Path $direct "hoi4.exe")) {
            return $direct
        }
    }
    return $null
}

function Assert-Hoi4NotRunning {
    if ($SkipProcessCheck) { return }
    $procs = Get-Process -Name "hoi4" -ErrorAction SilentlyContinue
    if ($procs) {
        throw "Detected running hoi4.exe (PID: $((($procs | ForEach-Object Id) -join ', '))). Close the game first."
    }
}

function Read-ValidatedManifest {
    if (-not (Test-Path $ManifestPath)) {
        throw "Missing manifest: $ManifestPath"
    }
    $m = Get-Content -Path $ManifestPath -Raw -Encoding UTF8 | ConvertFrom-Json
    foreach ($entry in $m.files) {
        $p = Join-Path $PayloadDir $entry.relative_path
        if (-not (Test-Path $p)) {
            throw "Missing payload file: $p"
        }
        $len = (Get-Item $p).Length
        if ($len -ne [int64]$entry.bytes) {
            throw "Payload size mismatch for $($entry.relative_path): got $len, expected $($entry.bytes)"
        }
        $sha = Get-FileSha256Lower -Path $p
        if ($sha -ne $entry.sha256.ToLowerInvariant()) {
            throw "Payload SHA-256 mismatch for $($entry.relative_path): got $sha, expected $($entry.sha256)"
        }
    }
    return $m
}

if (-not $Action) {
    if ($NonInteractive) {
        throw "Specify -Action install|uninstall|status in -NonInteractive mode."
    }
    Write-Host "============================================================"
    Write-Host " Optional HOI4 Performance Accelerator Installer (MIT)"
    Write-Host " Upstream: https://github.com/nsYW/HOI4-Perf-Accelerator"
    Write-Host "============================================================"
    Write-Host " [1] Install / Update (safe mode: preserves third-party version.dll)"
    Write-Host " [2] Uninstall cleanly (restores any backed-up plugin files)"
    Write-Host " [3] Check installation status"
    Write-Host " [0] Exit"
    $choice = Read-Host "Select action [1/2/3/0]"
    switch ($choice) {
        "1" { $Action = "install" }
        "2" { $Action = "uninstall" }
        "3" { $Action = "status" }
        default { Write-Host "Cancelled."; exit 0 }
    }
}

$manifest = Read-ValidatedManifest

if (-not $GameDir) {
    $GameDir = Resolve-SteamHoi4Dir
    if (-not $GameDir) {
        if ($NonInteractive) {
            throw "Could not auto-detect Hearts of Iron IV directory; pass -GameDir."
        }
        $GameDir = Read-Host "Enter full path to Hearts of Iron IV folder (containing hoi4.exe)"
    }
}

if (-not $GameDir -or -not (Test-Path (Join-Path $GameDir "hoi4.exe"))) {
    throw "Invalid HOI4 game directory (hoi4.exe not found): $GameDir"
}

$GameDir = (Resolve-Path $GameDir).Path
$ReceiptPath = Join-Path $GameDir "dhge_perf_install_receipt.json"
$PluginsDir = Join-Path $GameDir "plugins"
$DestVersion = Join-Path $GameDir "version.dll"
$DestPluginDll = Join-Path $PluginsDir "hoi4_perf_accel.dll"
$DestPluginIni = Join-Path $PluginsDir "hoi4_perf_accel.ini"

$PayVersion = Join-Path $PayloadDir "version.dll"
$PayPluginDll = Join-Path $PayloadDir "plugins\hoi4_perf_accel.dll"
$IniRel = if ($ObserverIni) { "plugins/hoi4_perf_accel_observer.ini" } elseif ($BenchIni) { "plugins/hoi4_perf_accel_bench.ini" } else { "plugins/hoi4_perf_accel.ini" }
$PayPluginIni = Join-Path $PayloadDir ($IniRel.Replace("/", "\"))

$HashVersion = ($manifest.files | Where-Object { $_.relative_path -eq "version.dll" }).sha256.ToLowerInvariant()
$HashPluginDll = ($manifest.files | Where-Object { $_.relative_path -eq "plugins/hoi4_perf_accel.dll" }).sha256.ToLowerInvariant()
$HashPluginIni = ($manifest.files | Where-Object { $_.relative_path -eq $IniRel }).sha256.ToLowerInvariant()

if ($Action -eq "status") {
    Write-Host "GameDir: $GameDir"
    Write-Host ("  version.dll:           " + ($(if (Test-Path $DestVersion) { Get-FileSha256Lower $DestVersion } else { "MISSING" })))
    Write-Host ("  plugins/hoi4_perf_accel.dll: " + ($(if (Test-Path $DestPluginDll) { Get-FileSha256Lower $DestPluginDll } else { "MISSING" })))
    Write-Host ("  plugins/hoi4_perf_accel.ini: " + ($(if (Test-Path $DestPluginIni) { Get-FileSha256Lower $DestPluginIni } else { "MISSING" })))
    Write-Host ("  Receipt present:       " + (Test-Path $ReceiptPath))
    exit 0
}

Assert-Hoi4NotRunning

if ($Action -eq "install") {
    $timestamp = Get-Date -Format "yyyyMMdd_HHmmss"
    $BackupRoot = Join-Path $GameDir ("_dhge_perf_backup\" + $timestamp)
    $pluginsCreated = -not (Test-Path $PluginsDir)
    $versionAction = "installed"
    $prevVersionSha = $null
    $prevDllSha = $null
    $prevIniSha = $null
    $prevDllBackup = $null
    $prevIniBackup = $null

    if (Test-Path $DestVersion) {
        $existingVerSha = Get-FileSha256Lower -Path $DestVersion
        $prevVersionSha = $existingVerSha
        if ($existingVerSha -eq $HashVersion) {
            $versionAction = "already_matches"
        }
        elseif ((Test-Path $ReceiptPath) -and ((Get-Content $ReceiptPath -Raw -Encoding UTF8 | ConvertFrom-Json).version_dll_sha256 -eq $existingVerSha)) {
            $versionAction = "updated"
        }
        else {
            # Safe coexistence rule: preserve any third-party version.dll
            $versionAction = "preserved_existing"
            Write-Host "[SAFE NOTICE] Existing non-matching version.dll detected ($existingVerSha)."
            Write-Host "              Leaving existing version.dll untouched; installing plugins\ only."
        }
    }

    if (Test-Path $DestPluginDll) {
        $prevDllSha = Get-FileSha256Lower -Path $DestPluginDll
    }
    if (Test-Path $DestPluginIni) {
        $prevIniSha = Get-FileSha256Lower -Path $DestPluginIni
    }

    if ($DryRun) {
        Write-Host "[DRY-RUN] Target GameDir: $GameDir"
        Write-Host "[DRY-RUN] version.dll plan: $versionAction"
        Write-Host "[DRY-RUN] Would write plugins\hoi4_perf_accel.dll ($HashPluginDll)"
        Write-Host "[DRY-RUN] Would write plugins\hoi4_perf_accel.ini from $IniRel ($HashPluginIni)"
        exit 0
    }

    if (-not (Test-Path $PluginsDir)) {
        New-Item -ItemType Directory -Path $PluginsDir -Force | Out-Null
    }

    if ($prevDllSha -and ($prevDllSha -ne $HashPluginDll)) {
        New-Item -ItemType Directory -Path $BackupRoot -Force | Out-Null
        $prevDllBackup = Join-Path $BackupRoot "hoi4_perf_accel.dll.bak"
        Copy-Item -Path $DestPluginDll -Destination $prevDllBackup -Force
    }
    if ($prevIniSha -and ($prevIniSha -ne $HashPluginIni)) {
        New-Item -ItemType Directory -Path $BackupRoot -Force | Out-Null
        $prevIniBackup = Join-Path $BackupRoot "hoi4_perf_accel.ini.bak"
        Copy-Item -Path $DestPluginIni -Destination $prevIniBackup -Force
    }

    if ($versionAction -in @("installed", "updated")) {
        Copy-Item -Path $PayVersion -Destination $DestVersion -Force
        if ((Get-FileSha256Lower -Path $DestVersion) -ne $HashVersion) {
            throw "Post-copy SHA-256 verification failed for version.dll"
        }
    }

    Copy-Item -Path $PayPluginDll -Destination $DestPluginDll -Force
    if ((Get-FileSha256Lower -Path $DestPluginDll) -ne $HashPluginDll) {
        throw "Post-copy SHA-256 verification failed for plugins\hoi4_perf_accel.dll"
    }

    Copy-Item -Path $PayPluginIni -Destination $DestPluginIni -Force
    if ((Get-FileSha256Lower -Path $DestPluginIni) -ne $HashPluginIni) {
        throw "Post-copy SHA-256 verification failed for plugins\hoi4_perf_accel.ini"
    }

    $receipt = [ordered]@{
        installed_at_utc       = (Get-Date).ToUniversalTime().ToString("o")
        game_dir               = $GameDir
        version_dll_action     = $versionAction
        version_dll_sha256     = $(if ($versionAction -eq "preserved_existing") { $prevVersionSha } else { $HashVersion })
        plugin_dll_sha256      = $HashPluginDll
        plugin_ini_source      = $IniRel
        plugin_ini_sha256      = $HashPluginIni
        plugins_dir_created    = $pluginsCreated
        prev_plugin_dll_backup = $prevDllBackup
        prev_plugin_ini_backup = $prevIniBackup
    }
    $receipt | ConvertTo-Json -Depth 4 | Set-Content -Path $ReceiptPath -Encoding UTF8

    Write-Host "[OK] Installed Optional Perf Accelerator to: $GameDir"
    Write-Host "     version.dll action: $versionAction"
    Write-Host "     plugin DLL sha256:  $HashPluginDll"
    Write-Host "     plugin INI source:  $IniRel"
    Write-Host "     Receipt written:    $ReceiptPath"
    exit 0
}

if ($Action -eq "uninstall") {
    if (-not (Test-Path $ReceiptPath)) {
        throw "Receipt not found ($ReceiptPath). Refusing blind deletion."
    }
    $receipt = Get-Content -Path $ReceiptPath -Raw -Encoding UTF8 | ConvertFrom-Json

    if ($DryRun) {
        Write-Host "[DRY-RUN] Would uninstall according to receipt: $ReceiptPath"
        exit 0
    }

    if ($receipt.version_dll_action -in @("installed", "updated", "already_matches")) {
        if (Test-Path $DestVersion) {
            $curVer = Get-FileSha256Lower -Path $DestVersion
            if ($curVer -eq $receipt.version_dll_sha256) {
                Remove-Item -Path $DestVersion -Force
                Write-Host "[OK] Removed version.dll"
            }
            else {
                Write-Host "[SKIP] version.dll hash changed since install; left untouched."
            }
        }
    }
    else {
        Write-Host "[KEEP] Preserved pre-existing third-party version.dll."
    }

    if ($receipt.prev_plugin_dll_backup -and (Test-Path $receipt.prev_plugin_dll_backup)) {
        Copy-Item -Path $receipt.prev_plugin_dll_backup -Destination $DestPluginDll -Force
        Write-Host "[OK] Restored previous plugins\hoi4_perf_accel.dll from backup."
    }
    elseif (Test-Path $DestPluginDll) {
        Remove-Item -Path $DestPluginDll -Force
        Write-Host "[OK] Removed plugins\hoi4_perf_accel.dll"
    }

    if ($receipt.prev_plugin_ini_backup -and (Test-Path $receipt.prev_plugin_ini_backup)) {
        Copy-Item -Path $receipt.prev_plugin_ini_backup -Destination $DestPluginIni -Force
        Write-Host "[OK] Restored previous plugins\hoi4_perf_accel.ini from backup."
    }
    elseif (Test-Path $DestPluginIni) {
        Remove-Item -Path $DestPluginIni -Force
        Write-Host "[OK] Removed plugins\hoi4_perf_accel.ini"
    }

    if ($receipt.plugins_dir_created -and (Test-Path $PluginsDir)) {
        $remaining = Get-ChildItem -Path $PluginsDir -Force -ErrorAction SilentlyContinue
        if (-not $remaining) {
            Remove-Item -Path $PluginsDir -Force
            Write-Host "[OK] Removed empty plugins\ folder."
        }
    }

    Remove-Item -Path $ReceiptPath -Force
    Write-Host "[OK] Clean uninstall finished."
    exit 0
}
'''

README_MD = """# Optional HOI4 Performance Accelerator Companion Package

这是一个**完全可选、与主模组物理隔离**的底层性能优化伴侣包（上游开源项目：`https://github.com/nsYW/HOI4-Perf-Accelerator`，MIT 协议）。

- **主模组零捆绑**：主创意工坊条目仅包含纯脚本与美术资产，不包含任何 `.dll` 或 `.bat` 文件。本伴侣包由本地工具脚本独立构建打包，不修改任何游戏本体或模组脚本，不改变游戏机制、数值、存档格式或联机校验和。
- **纯 0-RVA 动态语义解析与 Fail-Closed 保护**：支持 HOI4 `1.20.1+`（Windows x64 / Steam Proton）。若游戏后续小版本更新导致某个子系统特征变更，对应钩子会自动安全回退原版引擎路径，不会强行写入未知偏移。

## 安装与卸载（Windows x64）

1. 关闭正在运行的 `hoi4.exe`。
2. 双击运行同目录下的 `一键安装_卸载.bat`（或右键使用 PowerShell 运行 `install_uninstall_perf.ps1`）。
3. 脚本会自动执行以下安全动作：
   - 通过 Steam 注册表与 `libraryfolders.vdf` 自动定位 `Hearts of Iron IV` 根目录（含 `hoi4.exe`）。
   - 安装前逐一校验 `payload/` 下每个文件的 SHA-256 校验和。
   - **第三方 `version.dll` 保护**：若游戏目录中已存在非本包版本的 `version.dll`，安装器**绝不覆盖**，仅安装 `plugins\\hoi4_perf_accel.dll` 与 `plugins\\hoi4_perf_accel.ini`（默认关闭高频 benchmark 日志 `log_bench = 0`；如需跑性能测试日志，可传 `-BenchIni`）。
   - 写入 `dhge_perf_install_receipt.json` 并备份原有同名插件配置，支持一键完整卸载还原。

## Linux / Steam Deck (Proton)

将 `payload/version.dll` 与 `payload/plugins/` 手动复制到游戏根目录后，在 Steam 启动选项中添加：

```text
WINEDLLOVERRIDES="version=n,b" %command%
```

## 哈希与校验清单

详见 `payload/manifest_sha256.json` 及 `LICENSE_MIT_HOI4_Perf_Accelerator.txt`。
"""


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest().lower()


def build_stage(zip_path: Path, stage_dir: Path) -> dict:
    if not zip_path.is_file():
        raise FileNotFoundError(f"Source perf archive not found: {zip_path}")

    extracted: dict[str, bytes] = {}
    with zipfile.ZipFile(zip_path, "r") as zf:
        for member, (exp_size, exp_sha) in EXPECTED_ARCHIVE_MEMBERS.items():
            raw = zf.read(member)
            got_sha = sha256_bytes(raw)
            if len(raw) != exp_size:
                raise ValueError(
                    f"Size mismatch in zip for {member}: got {len(raw)}, expected {exp_size}"
                )
            if got_sha != exp_sha:
                raise ValueError(
                    f"SHA-256 mismatch in zip for {member}: got {got_sha}, expected {exp_sha}"
                )
            extracted[member] = raw

    ini_bench = extracted["plugins/hoi4_perf_accel.ini"]
    ini_text = ini_bench.decode("utf-8")
    new_ini_text, n_rep = re.subn(
        r"(?m)^log_bench\s*=\s*1\b", "log_bench = 0", ini_text, count=1
    )
    if n_rep != 1:
        raise ValueError(f"Expected 1 log_bench = 1 replacement, got {n_rep}")
    if re.search(r"(?m)^log_bench\s*=\s*1\b", new_ini_text):
        raise ValueError("log_bench = 1 still present in player default ini")
    ini_player = new_ini_text.encode("utf-8")

    # Observer/QA Turbo preset: keep log_bench = 1 for ms/day telemetry, cap Speed-5 foreground
    # rendering to 20 FPS (50ms) and background to 500ms, and use fast deflate level 3 for saves.
    obs_text = ini_text
    obs_text, _ = re.subn(r"(?m)^fg_speed5_render_ms\s*=\s*\d+\b", "fg_speed5_render_ms = 50", obs_text, count=1)
    obs_text, _ = re.subn(r"(?m)^bg_render_interval_ms\s*=\s*\d+\b", "bg_render_interval_ms = 500", obs_text, count=1)
    obs_text, _ = re.subn(r"(?m)^deflate_level_cap\s*=\s*\d+\b", "deflate_level_cap = 3", obs_text, count=1)
    ini_observer = obs_text.encode("utf-8")

    payload_dir = stage_dir / "payload"
    plugins_dir = payload_dir / "plugins"
    plugins_dir.mkdir(parents=True, exist_ok=True)

    outputs: list[tuple[str, bytes]] = [
        ("version.dll", extracted["version.dll"]),
        ("plugins/hoi4_perf_accel.dll", extracted["plugins/hoi4_perf_accel.dll"]),
        ("plugins/hoi4_perf_accel.ini", ini_player),
        ("plugins/hoi4_perf_accel_bench.ini", ini_bench),
        ("plugins/hoi4_perf_accel_observer.ini", ini_observer),
    ]

    manifest_files = []
    for rel, data in outputs:
        out_fp = payload_dir / rel
        out_fp.parent.mkdir(parents=True, exist_ok=True)
        out_fp.write_bytes(data)
        manifest_files.append(
            {
                "relative_path": rel,
                "bytes": len(data),
                "sha256": sha256_bytes(data),
            }
        )

    manifest = {
        "package": "Darkest Hour: Shattered Dawn - Optional Perf Accelerator",
        "upstream_repo": UPSTREAM_REPO,
        "upstream_workshop_id": WORKSHOP_ID,
        "license": "MIT",
        "staged_utc": _dt.datetime.now(_dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "source_zip_sha256": sha256_bytes(zip_path.read_bytes()),
        "files": manifest_files,
    }
    (payload_dir / "manifest_sha256.json").write_text(
        json.dumps(manifest, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )

    (stage_dir / "descriptor.mod").write_text(DESCRIPTOR_MOD, encoding="utf-8")
    (stage_dir / "LICENSE_MIT_HOI4_Perf_Accelerator.txt").write_text(
        MIT_LICENSE_TEXT, encoding="utf-8"
    )
    (stage_dir / "README_OPTIONAL_PERF.md").write_text(README_MD, encoding="utf-8")
    (stage_dir / "install_uninstall_perf.ps1").write_bytes(
        b"\xef\xbb\xbf" + PS1_INSTALLER.encode("utf-8")
    )
    (stage_dir / "一键安装_卸载.bat").write_text(BAT_LAUNCHER, encoding="utf-8", newline="\r\n")
    return manifest


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--zip", type=Path, default=DEFAULT_ZIP)
    ap.add_argument("--out", type=Path, default=DEFAULT_STAGE)
    args = ap.parse_args()
    manifest = build_stage(args.zip, args.out)
    print(f"STAGED OPTIONAL PERF ADDON -> {args.out}")
    for it in manifest["files"]:
        print(f"  {it['relative_path']}: {it['bytes']} B sha256={it['sha256']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
