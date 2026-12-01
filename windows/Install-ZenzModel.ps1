[CmdletBinding()]
param(
    [ValidateSet('small','xsmall')]
    [string]$Model = 'small',
    [string]$ModelPath,
    [switch]$DryRun,
    [switch]$SelfTest,
    [string]$WeaselDll
)
$ErrorActionPreference = 'Stop'
$package = Join-Path $PSScriptRoot 'artifacts'
$modelVariants = @{
    small = @{ Name='small'; Description='Zenz v3.2 Small (~70 MiB, 95.1M parameters)'; Url='https://huggingface.co/Miwa-Keita/zenz-v3.2-small-gguf/resolve/ef3e66e3665fe6a19598e6578e9b88a994b647fd/ggml-model-Q5_K_M.gguf'; Sha256='29c223d4c23327b80fd13ebb5ab2555057a46317997d5da391584ffbef0db673'; Revision='ef3e66e3665fe6a19598e6578e9b88a994b647fd' }
    xsmall = @{ Name='xsmall'; Description='Zenz v3.2 XSmall (~20 MiB, 25.6M parameters)'; Url='https://huggingface.co/Miwa-Keita/zenz-v3.2-xsmall-gguf/resolve/42cab8392a3727d1cf80932cf2275b7d523fbb9f/ggml-model-Q5_K_M.gguf'; Sha256='00c64b3d318045a708d0cad5434faccab10f5481a49e6362864551fd0995fa58'; Revision='42cab8392a3727d1cf80932cf2275b7d523fbb9f' }
}
$modelVariant = $modelVariants[$Model]
$modelSha = $modelVariant.Sha256
$moduleFile = 'sbzr_japanese_native.dll'
$moduleSha = '5a4d755cc192ee6365a2d0804811b8c0780cc29ed5615ada5115907678d27b83'
$luaSymbols = @('lua_createtable','lua_getfield','lua_newuserdatauv','lua_pushcclosure','lua_pushnil','lua_pushnumber','lua_pushvalue','lua_rawgeti','lua_rawlen','lua_rawseti','lua_setfield','lua_setmetatable','lua_settop','lua_tolstring','lua_touserdata','lua_type')

function Get-Sha256([string]$Path) { (Get-FileHash -LiteralPath $Path -Algorithm SHA256).Hash.ToLowerInvariant() }
function Assert-Hash([string]$Path,[string]$Expected) {
    $actual = Get-Sha256 $Path
    if ($actual -ne $Expected) { throw "SHA-256 mismatch for $Path (expected $Expected, got $actual)" }
}
function Install-VerifiedFile([string]$Source,[string]$Destination,[string]$Expected,[switch]$ReplaceDifferent) {
    if (Test-Path -LiteralPath $Destination -PathType Leaf) {
        $actual = Get-Sha256 $Destination
        if ($actual -eq $Expected) { return }
        if (!$ReplaceDifferent) { throw "Refusing to replace different user file: $Destination" }
    }
    $temporary = Join-Path (Split-Path -Parent $Destination) ('.' + [IO.Path]::GetFileName($Destination) + '.' + [guid]::NewGuid().ToString('N') + '.tmp')
    try {
        Copy-Item -LiteralPath $Source -Destination $temporary
        Assert-Hash $temporary $Expected
        Move-Item -LiteralPath $temporary -Destination $Destination -Force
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
    if (!$env:APPDATA -or !$env:LOCALAPPDATA) { throw 'APPDATA/LOCALAPPDATA are unavailable; run this script in a normal Windows user session.' }
    $default = [IO.Path]::GetFullPath((Join-Path $env:APPDATA 'Rime')).TrimEnd('\')
    $registered = $null
    try { $registered = (Get-ItemProperty -LiteralPath 'HKCU:\Software\Rime\Weasel' -Name RimeUserDir -ErrorAction Stop).RimeUserDir } catch [System.Management.Automation.ItemNotFoundException] {} catch {}
    if ($registered) {
        $resolved = [IO.Path]::GetFullPath([Environment]::ExpandEnvironmentVariables($registered)).TrimEnd('\')
        if ($resolved -ine $default) { throw "RimeUserDir is outside the supported user profile path. Expected $default, found $resolved" }
    }
    return $default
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
    $identity = [Security.Principal.WindowsIdentity]::GetCurrent()
    $principal = [Security.Principal.WindowsPrincipal]::new($identity)
    if ($principal.IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)) { throw 'Run from a normal, non-elevated PowerShell session.' }
    if (!(Test-Path -LiteralPath $DllPath -PathType Leaf)) { throw "Weasel librime not found: $DllPath" }
    $info = Get-PeInfo $DllPath
    if ($info.Machine -ne 0x8664) { throw 'This package is x64 only; the selected Weasel rime.dll must also be x64.' }
    $missing = @($luaSymbols | Where-Object { $info.Exports -notcontains $_ })
    if ($missing.Count) { throw "Weasel rime.dll does not export the required Lua API names: $($missing -join ', '). This package needs Lua 5.4; it will not modify rime.dll." }
}
function Get-ModulePath([string]$Root) {
    $name = 'sbzr_japanese_native-' + $moduleSha.Substring(0,16) + '.dll'
    return @{ Name=$name; Path=(Join-Path $Root $name) }
}
function Write-Runtime([string]$Root,[string]$ModuleName) {
    $path = Join-Path $Root 'runtime.txt'
    $content = $ModuleName + "`n`n"
    if (Test-Path -LiteralPath $path -PathType Leaf) {
        $existing = [IO.File]::ReadAllText($path)
        if ($existing -eq $content) { return }
        if ($existing -notmatch '^sbzr_japanese_native-[0-9a-f]{16}\.dll\r?\n\r?\n?$') { throw "Refusing to replace an unexpected runtime manifest: $path" }
    }
    $temp = $path + '.' + [guid]::NewGuid().ToString('N') + '.tmp'
    try { [IO.File]::WriteAllText($temp,$content,[Text.Encoding]::ASCII); Move-Item -LiteralPath $temp -Destination $path }
    finally { if (Test-Path -LiteralPath $temp) { Remove-Item -LiteralPath $temp -Force } }
}

if ($ModelPath) {
    $resolvedModelPath = [IO.Path]::GetFullPath($ModelPath)
    if (!(Test-Path -LiteralPath $resolvedModelPath -PathType Leaf)) { throw "Manual model path does not exist: $resolvedModelPath" }
    $manualSha = Get-Sha256 $resolvedModelPath
    $matched = @($modelVariants.Values | Where-Object { $_.Sha256 -eq $manualSha })
    if ($matched.Count -ne 1) { throw "Manual model is not a recognized Zenz v3.2 Small/XSmall file (SHA-256: $manualSha)" }
    $modelVariant = $matched[0]
    $Model = $modelVariant.Name
    $modelSha = $modelVariant.Sha256
}
$modelUrl = $modelVariant.Url
$manualModelSource = if ($ModelPath) { $resolvedModelPath } else { $null }
$sourceDll = Join-Path $package $moduleFile
$libcxx = Join-Path $package 'libc++.dll'
$libunwind = Join-Path $package 'libunwind.dll'
foreach ($file in @($sourceDll,$libcxx,$libunwind)) { if (!(Test-Path -LiteralPath $file -PathType Leaf)) { throw "Package file missing: $file" } }
Assert-Hash $sourceDll $moduleSha
$packageInfo = Get-PeInfo $sourceDll
if ($packageInfo.Machine -ne 0x8664 -or $packageInfo.Exports -notcontains 'luaopen_sbzr_japanese_native') { throw 'The bundled Zenz module is not an x64 DLL with the expected Lua entry point.' }
$weasel = Find-WeaselDll
Assert-UserSessionAndLuaHost $weasel
$rimeRoot = Get-RimeRoot
$cacheRoot = Join-Path $env:LOCALAPPDATA 'Triweave\RimeModels'
$targetRoot = Join-Path $rimeRoot 'sbzr-japanese-local'
$module = Get-ModulePath $targetRoot

if ($SelfTest) {
    Write-Output "Self-test model variant: $($modelVariant.Description)"
    $scratch = Join-Path ([IO.Path]::GetTempPath()) ('rime-zenz-selftest-' + [guid]::NewGuid().ToString('N'))
    try {
        New-Item -ItemType Directory -Path $scratch | Out-Null
        $sentinel = Join-Path $scratch 'jaroomaji.user.dict.yaml'
        [IO.File]::WriteAllText($sentinel,'preserve-user-data')
        $dest = Join-Path $scratch $module.Name
        Install-VerifiedFile $sourceDll $dest $moduleSha
        foreach ($runtime in @($libcxx,$libunwind)) { Install-VerifiedFile $runtime (Join-Path $scratch (Split-Path -Leaf $runtime)) (Get-Sha256 $runtime) }
        Write-Runtime $scratch $module.Name
        Assert-Hash $dest $moduleSha
        if ((Get-Content -Raw $sentinel).Trim() -ne 'preserve-user-data') { throw 'User dictionary preservation check failed.' }
        Write-Output 'Self-test passed: staged hashed DLL/runtime manifest and preserved sentinel; no download, deploy, or registry write.'
    } finally { if (Test-Path -LiteralPath $scratch) { Remove-Item -LiteralPath $scratch -Recurse -Force } }
    exit 0
}

Write-Output "Weasel x64 Lua API preflight passed: $weasel"
Write-Output "Rime user data: $rimeRoot"
Write-Output "Local model cache: $cacheRoot"
if ($DryRun) { Write-Output "DRY RUN: would install $($modelVariant.Description) (revision $($modelVariant.Revision)) and the verified x64 Lua module; no files/downloads/deployments changed."; exit 0 }
New-Item -ItemType Directory -Path $cacheRoot,$targetRoot -Force | Out-Null
$modelCache = Join-Path $cacheRoot ("zenz-v3.2-$Model.gguf")
if ($manualModelSource) {
    Install-VerifiedFile $manualModelSource $modelCache $modelSha -ReplaceDifferent
} elseif (!(Test-Path -LiteralPath $modelCache -PathType Leaf) -or (Get-Sha256 $modelCache) -ne $modelSha) {
    $temp = Join-Path $cacheRoot ('.zenz-' + [guid]::NewGuid().ToString('N') + '.tmp')
    try { Invoke-WebRequest -Uri $modelUrl -OutFile $temp; Assert-Hash $temp $modelSha; Move-Item -LiteralPath $temp -Destination $modelCache -Force }
    finally { if (Test-Path -LiteralPath $temp) { Remove-Item -LiteralPath $temp -Force } }
}
Install-VerifiedFile $modelCache (Join-Path $targetRoot 'model.gguf') $modelSha -ReplaceDifferent
Install-VerifiedFile $sourceDll $module.Path $moduleSha
foreach ($runtime in @($libcxx,$libunwind)) { Install-VerifiedFile $runtime (Join-Path $targetRoot (Split-Path -Leaf $runtime)) (Get-Sha256 $runtime) }
Write-Runtime $targetRoot $module.Name
Write-Output "$($modelVariant.Description) installed for this Windows user. Deploy Rime from the Weasel tray menu; this script did not invoke deployment."
Write-Output 'After deployment, switch to jaroomaji and use Ctrl+Shift+J to toggle Zenz. Confirm actual candidate ranking changes.'
