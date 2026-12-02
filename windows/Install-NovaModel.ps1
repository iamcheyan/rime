[CmdletBinding()]
param(
    [switch]$DryRun,
    [switch]$SelfTest,
    [switch]$Deploy,
    [string]$RimeDir,
    [string]$WeaselDll
)
$ErrorActionPreference = 'Stop'
$package = Join-Path $PSScriptRoot 'artifacts'
$modelUrl = 'https://github.com/nova-ime/nova-model/releases/download/v1/gpt2.gguf'
$modelSha = 'b72e0c8728e05454677373c700aba7860c8595c589d73b39683e3de2671708e3'
$moduleFile = 'sbzr_nova_native.dll'
$moduleSha = '0146c371e9eb877c49a8403a0094583aad63d5e25e3a9f1d1dceec5a9220a1b6'
$luaSymbols = @('lua_createtable','lua_getfield','lua_newuserdatauv','lua_pushboolean','lua_pushcclosure','lua_pushinteger','lua_pushnil','lua_pushnumber','lua_pushvalue','lua_rawgeti','lua_rawlen','lua_rawseti','lua_setfield','lua_setmetatable','lua_settop','lua_toboolean','lua_tolstring','lua_touserdata')

function Get-Sha256([string]$Path) { (Get-FileHash -LiteralPath $Path -Algorithm SHA256).Hash.ToLowerInvariant() }
function Assert-Hash([string]$Path,[string]$Expected) {
    $actual = Get-Sha256 $Path
    if ($actual -ne $Expected) { throw "SHA-256 mismatch for $Path (expected $Expected, got $actual)" }
}
function Install-VerifiedFile([string]$Source,[string]$Destination,[string]$Expected) {
    if (Test-Path -LiteralPath $Destination -PathType Leaf) { Assert-Hash $Destination $Expected; return }
    $temporary = Join-Path (Split-Path -Parent $Destination) ('.' + [IO.Path]::GetFileName($Destination) + '.' + [guid]::NewGuid().ToString('N') + '.tmp')
    try {
        Copy-Item -LiteralPath $Source -Destination $temporary
        Assert-Hash $temporary $Expected
        Move-Item -LiteralPath $temporary -Destination $Destination
    } finally { if (Test-Path -LiteralPath $temporary) { Remove-Item -LiteralPath $temporary -Force } }
}
function Get-PeInfo([string]$Path) {
    $stream = [IO.File]::OpenRead($Path)
    try {
        $reader = [IO.BinaryReader]::new($stream)
        if ([Text.Encoding]::ASCII.GetString($reader.ReadBytes(2)) -ne 'MZ') { throw "Not a PE file: $Path" }
        $stream.Position = 0x3c
        $peOffset = $reader.ReadInt32()
        $stream.Position = $peOffset
        if ([Text.Encoding]::ASCII.GetString($reader.ReadBytes(4)) -ne "PE`0`0") { throw "Invalid PE signature: $Path" }
        $machine = $reader.ReadUInt16()
        $stream.Position = $peOffset + 20
        $optionalSize = $reader.ReadUInt16()
        $optionalOffset = $peOffset + 24
        $stream.Position = $optionalOffset
        $magic = $reader.ReadUInt16()
        $directoryOffset = if ($magic -eq 0x10b) { $optionalOffset + 96 } elseif ($magic -eq 0x20b) { $optionalOffset + 112 } else { throw "Unsupported PE optional header: $Path" }
        $stream.Position = $optionalOffset + 64
        $headersSize = $reader.ReadUInt32()
        $stream.Position = $directoryOffset
        $exportRva = $reader.ReadUInt32()
        if (!$exportRva) { throw "PE file has no export table: $Path" }
        $sectionCount = 0
        $stream.Position = $peOffset + 6
        $sectionCount = $reader.ReadUInt16()
        $sectionTable = $optionalOffset + $optionalSize
        $sections = @()
        for ($i=0; $i -lt $sectionCount; $i++) {
            $stream.Position = $sectionTable + 40*$i + 8
            $virtualSize = $reader.ReadUInt32(); $virtualAddress = $reader.ReadUInt32(); $rawSize = $reader.ReadUInt32(); $rawPointer = $reader.ReadUInt32()
            $sections += [pscustomobject]@{ VA=$virtualAddress; VSize=$virtualSize; Raw=$rawSize; Ptr=$rawPointer }
        }
        $rvaToOffset = { param([uint32]$Rva) if ($Rva -lt $headersSize) { return [int64]$Rva }; foreach ($section in $sections) { $span=[Math]::Max([double]$section.VSize,[double]$section.Raw); if ($Rva -ge $section.VA -and $Rva -lt ($section.VA+$span)) { return [int64]($section.Ptr+$Rva-$section.VA) } }; throw ('Unmapped PE RVA: 0x{0:x}' -f $Rva) }
        $exportOffset = & $rvaToOffset $exportRva
        $stream.Position = $exportOffset + 24
        $nameCount = $reader.ReadUInt32(); $stream.Position = $exportOffset + 32
        $namesRva = $reader.ReadUInt32(); $namesOffset = & $rvaToOffset $namesRva
        $exports = @()
        for ($i=0; $i -lt $nameCount; $i++) {
            $stream.Position = $namesOffset + 4*$i; $nameRva = $reader.ReadUInt32(); $stream.Position = & $rvaToOffset $nameRva
            $bytes = [Collections.Generic.List[byte]]::new()
            while (($b=$reader.ReadByte()) -ne 0) { $bytes.Add($b) }
            $exports += [Text.Encoding]::ASCII.GetString($bytes.ToArray())
        }
        return [pscustomobject]@{ Machine=$machine; Exports=$exports }
    } finally { $stream.Dispose() }
}
function Get-RimeRoot {
    if ($RimeDir) { return [IO.Path]::GetFullPath($RimeDir).TrimEnd('\') }
    if (!$env:APPDATA -or !$env:LOCALAPPDATA) { throw 'APPDATA/LOCALAPPDATA are unavailable; run this script in a normal Windows user session or pass -RimeDir.' }
    $registered = $null
    try { $registered = (Get-ItemProperty -LiteralPath 'HKCU:\Software\Rime\Weasel' -Name RimeUserDir -ErrorAction Stop).RimeUserDir } catch [System.Management.Automation.ItemNotFoundException] {} catch {}
    if ($registered) {
        return [IO.Path]::GetFullPath([Environment]::ExpandEnvironmentVariables($registered)).TrimEnd('\')
    }
    return [IO.Path]::GetFullPath((Join-Path $env:APPDATA 'Rime')).TrimEnd('\')
}
function Find-WeaselDll {
    if ($WeaselDll) { return [IO.Path]::GetFullPath($WeaselDll) }
    foreach ($view in @([Microsoft.Win32.RegistryView]::Registry64,[Microsoft.Win32.RegistryView]::Registry32)) {
        $base = [Microsoft.Win32.RegistryKey]::OpenBaseKey([Microsoft.Win32.RegistryHive]::LocalMachine,$view)
        try {
            $key = $base.OpenSubKey('Software\Rime\Weasel')
            if ($key) {
                foreach ($name in @('WeaselRoot','InstallDir')) {
                    $root = $key.GetValue($name)
                    if ($root -and (Test-Path -LiteralPath (Join-Path $root 'rime.dll'))) { return Join-Path $root 'rime.dll' }
                }
            }
        } finally { $base.Dispose() }
    }
    throw 'Cannot locate the installed Weasel rime.dll. Pass -WeaselDll with its path.'
}
function Assert-UserSessionAndLuaHost([string]$DllPath) {
    if (!(Test-Path -LiteralPath $DllPath -PathType Leaf)) { throw "Weasel librime not found: $DllPath" }
    $info = Get-PeInfo $DllPath
    if ($info.Machine -ne 0x8664) { throw 'This package is x64 only; the selected Weasel rime.dll must also be x64.' }
    $missing = @($luaSymbols | Where-Object { $info.Exports -notcontains $_ })
    if ($missing.Count) { throw "Weasel rime.dll does not export the required Lua API names: $($missing -join ', '). This package needs Lua 5.4; it will not modify rime.dll." }
}
function Get-ModulePath([string]$Root) {
    $name = 'sbzr_nova_native-' + $moduleSha.Substring(0,16) + '.dll'
    return @{ Name=$name; Path=(Join-Path $Root $name) }
}
function Write-Runtime([string]$Root,[string]$ModuleName) {
    $path = Join-Path $Root 'runtime.txt'
    $content = $ModuleName + "`n`n"
    if (Test-Path -LiteralPath $path -PathType Leaf) {
        $existing = [IO.File]::ReadAllText($path)
        if ($existing -eq $content) { return }
        if ($existing -notmatch '^sbzr_nova_native-[0-9a-f]{16}\.dll\r?\n\r?\n?$') { throw "Refusing to replace an unexpected runtime manifest: $path" }
    }
    $temp = $path + '.' + [guid]::NewGuid().ToString('N') + '.tmp'
    try {
        [IO.File]::WriteAllText($temp,$content,[Text.Encoding]::ASCII)
        if (Test-Path -LiteralPath $path -PathType Leaf) { [IO.File]::Replace($temp,$path,[NullString]::Value) }
        else { [IO.File]::Move($temp,$path) }
    }
    finally { if (Test-Path -LiteralPath $temp) { Remove-Item -LiteralPath $temp -Force } }
}

$sourceDll = Join-Path $package $moduleFile
if (!(Test-Path -LiteralPath $sourceDll -PathType Leaf)) { throw "Package file missing: $sourceDll" }
$optionalRuntimes = @('libc++.dll','libunwind.dll') | ForEach-Object { Join-Path $package $_ } | Where-Object { Test-Path -LiteralPath $_ -PathType Leaf }
Assert-Hash $sourceDll $moduleSha
$packageInfo = Get-PeInfo $sourceDll
if ($packageInfo.Machine -ne 0x8664 -or $packageInfo.Exports -notcontains 'luaopen_sbzr_nova_native') { throw 'The bundled Nova module is not an x64 DLL with the expected Lua entry point.' }
$weasel = Find-WeaselDll
Assert-UserSessionAndLuaHost $weasel
$rimeRoot = Get-RimeRoot
$cacheRoot = Join-Path $env:LOCALAPPDATA 'Triweave\RimeModels'
$targetRoot = Join-Path $rimeRoot 'sbzr-nova-local'
$module = Get-ModulePath $targetRoot

if ($SelfTest) {
    $scratch = Join-Path ([IO.Path]::GetTempPath()) ('rime-nova-selftest-' + [guid]::NewGuid().ToString('N'))
    try {
        New-Item -ItemType Directory -Path $scratch | Out-Null
        $sentinel = Join-Path $scratch 'sbzr.shortcut.dict.yaml'
        [IO.File]::WriteAllText($sentinel,'preserve-user-data')
        $dest = Join-Path $scratch $module.Name
        Install-VerifiedFile $sourceDll $dest $moduleSha
        foreach ($runtime in $optionalRuntimes) { Install-VerifiedFile $runtime (Join-Path $scratch (Split-Path -Leaf $runtime)) (Get-Sha256 $runtime) }
        [IO.File]::WriteAllText((Join-Path $scratch 'runtime.txt'), "sbzr_nova_native-acd53ab64fbadbb8a.dll`n`n")
        Write-Runtime $scratch $module.Name
        if ([IO.File]::ReadAllText((Join-Path $scratch 'runtime.txt')) -ne ($module.Name + "`n`n")) { throw 'Runtime manifest upgrade check failed.' }
        Assert-Hash $dest $moduleSha
        if ((Get-Content -Raw $sentinel).Trim() -ne 'preserve-user-data') { throw 'User dictionary preservation check failed.' }
        Write-Output 'Self-test passed: staged hashed DLL/runtime manifest and preserved sentinel; no download, deploy, or registry write.'
    } finally { if (Test-Path -LiteralPath $scratch) { Remove-Item -LiteralPath $scratch -Recurse -Force } }
    exit 0
}

Write-Output "Weasel x64 Lua API preflight passed: $weasel"
Write-Output "Rime user data: $rimeRoot"
Write-Output "Local model cache: $cacheRoot"
if ($DryRun) { Write-Output 'DRY RUN: would install the pinned Nova v1 model and verified x64 Lua module under this user profile; no files/downloads/deployments changed.'; exit 0 }
New-Item -ItemType Directory -Path $cacheRoot,$targetRoot -Force | Out-Null
$modelCache = Join-Path $cacheRoot 'nova-gpt2.gguf'
if (!(Test-Path -LiteralPath $modelCache -PathType Leaf) -or (Get-Sha256 $modelCache) -ne $modelSha) {
    $temp = Join-Path $cacheRoot ('.nova-' + [guid]::NewGuid().ToString('N') + '.tmp')
    try {
        if (Get-Command curl.exe -ErrorAction SilentlyContinue) { & curl.exe -fsSL --retry 2 -o $temp $modelUrl }
        else { Invoke-WebRequest -UseBasicParsing -Uri $modelUrl -OutFile $temp }
        Assert-Hash $temp $modelSha
        Move-Item -LiteralPath $temp -Destination $modelCache -Force
    }
    finally { if (Test-Path -LiteralPath $temp) { Remove-Item -LiteralPath $temp -Force } }
}
Install-VerifiedFile $modelCache (Join-Path $targetRoot 'gpt2.gguf') $modelSha
Install-VerifiedFile $sourceDll $module.Path $moduleSha
foreach ($runtime in $optionalRuntimes) { Install-VerifiedFile $runtime (Join-Path $targetRoot (Split-Path -Leaf $runtime)) (Get-Sha256 $runtime) }
Write-Runtime $targetRoot $module.Name
if ($Deploy) {
    $deployer = Join-Path (Split-Path -Parent $weasel) 'WeaselDeployer.exe'
    if (Test-Path -LiteralPath $deployer -PathType Leaf) {
        Write-Output "Deploying Weasel via $deployer /deploy..."
        & $deployer /deploy
    } else {
        Write-Output 'Nova files installed. WeaselDeployer.exe not found; deploy Rime from the Weasel tray menu.'
    }
} else {
    Write-Output 'Nova files installed for this Windows user. Deploy Rime from the Weasel tray menu; this script did not invoke deployment.'
}
Write-Output 'After deployment, enable GPT-2 in sbzr with Ctrl+Shift+F8 and verify an actual promoted candidate marker.'
