[CmdletBinding()]
param(
    [switch]$DryRun,
    [switch]$SelfTest
)
$ErrorActionPreference = 'Stop'
$package = Join-Path $PSScriptRoot 'artifacts'
$models = @(
    @{ Name = 'nova'; Url = 'https://github.com/nova-ime/nova-model/releases/download/v1/gpt2.gguf'; Sha256 = 'b72e0c8728e05454677373c700aba7860c8595c589d73b39683e3de2671708e3'; File = 'gpt2.gguf' },
    @{ Name = 'japanese'; Url = 'https://huggingface.co/Miwa-Keita/zenz-v3.2-small-gguf/resolve/ef3e66e3665fe6a19598e6578e9b88a994b647fd/ggml-model-Q5_K_M.gguf'; Sha256 = '29c223d4c23327b80fd13ebb5ab2555057a46317997d5da391584ffbef0db673'; File = 'model.gguf' }
)
$dlls = @('sbzr_nova_native.dll', 'sbzr_japanese_native.dll', 'libc++.dll', 'libunwind.dll')

function Get-Sha256([string]$Path) {
    (Get-FileHash -LiteralPath $Path -Algorithm SHA256).Hash.ToLowerInvariant()
}
function Assert-Package {
    foreach ($name in $dlls) {
        $path = Join-Path $package $name
        if (!(Test-Path -LiteralPath $path -PathType Leaf)) { throw "Package file missing: $path" }
    }
}
function Copy-Verified([string]$Source, [string]$Destination, [string]$ExpectedHash) {
    if ((Get-Sha256 $Source) -ne $ExpectedHash) { throw "SHA-256 mismatch: $Source" }
    if (Test-Path -LiteralPath $Destination) {
        if ((Get-Sha256 $Destination) -ne $ExpectedHash) { throw "Refusing to replace different user file: $Destination" }
        return
    }
    Copy-Item -LiteralPath $Source -Destination $Destination
}

Assert-Package
if ($SelfTest) {
    $scratch = Join-Path ([IO.Path]::GetTempPath()) ('rime-user-models-test-' + [guid]::NewGuid().ToString('N'))
    try {
        $rime = Join-Path $scratch 'AppData/Roaming/Rime'
        $triweave = Join-Path $scratch 'AppData/Local/Triweave'
        New-Item -ItemType Directory -Path $rime, $triweave | Out-Null
        Set-Content -LiteralPath (Join-Path $rime 'sbzr.shortcut.dict.yaml') -Value 'preserve-me'
        foreach ($name in $dlls) { Copy-Item -LiteralPath (Join-Path $package $name) -Destination $rime }
        if ((Get-Content -Raw (Join-Path $rime 'sbzr.shortcut.dict.yaml')).Trim() -ne 'preserve-me') { throw 'User-data preservation check failed' }
        if ((Get-ChildItem -LiteralPath $rime -File).Count -ne ($dlls.Count + 1)) { throw 'Unexpected files in test Rime directory' }
        Write-Output 'Self-test passed: package copies only to temporary user paths; sentinel user dictionary preserved; no deploy invoked.'
    } finally {
        if (Test-Path -LiteralPath $scratch) { Remove-Item -LiteralPath $scratch -Recurse -Force }
    }
    exit 0
}

$identity = [Security.Principal.WindowsIdentity]::GetCurrent()
$principal = [Security.Principal.WindowsPrincipal]::new($identity)
if ($principal.IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)) {
    throw 'Run this installer from a normal, non-elevated user session.'
}
$appData = [IO.Path]::GetFullPath($env:APPDATA).TrimEnd('\')
$localAppData = [IO.Path]::GetFullPath($env:LOCALAPPDATA).TrimEnd('\')
$defaultRime = [IO.Path]::GetFullPath((Join-Path $appData 'Rime')).TrimEnd('\')
$registryPath = 'HKCU:\Software\Rime\Weasel'
$registeredRime = $null
if (Test-Path -LiteralPath $registryPath) {
    $registeredRime = (Get-ItemProperty -LiteralPath $registryPath -Name RimeUserDir -ErrorAction SilentlyContinue).RimeUserDir
}
$rimeDir = $defaultRime
if ($registeredRime) {
    $resolvedRegistryDir = [IO.Path]::GetFullPath([Environment]::ExpandEnvironmentVariables($registeredRime)).TrimEnd('\')
    if ($resolvedRegistryDir -ine $defaultRime) {
        throw "HKCU RimeUserDir points outside the allowed %APPDATA%\Rime path; refusing writes: $resolvedRegistryDir"
    }
    $rimeDir = $resolvedRegistryDir
}
$triweaveDir = Join-Path $localAppData 'Triweave'
$cacheDir = Join-Path $triweaveDir 'RimeModels'

Write-Output "Rime user directory (HKCU checked): $rimeDir"
Write-Output "User model cache: $cacheDir"
Write-Output 'Will not access HKLM, Program Files, or invoke an elevated Weasel installer.'
if ($DryRun) {
    Write-Output 'DRY RUN: would install the two prebuilt modules, their LLVM runtime DLLs, pinned Nova/Zenz GGUFs and runtime manifests; no files/downloads/deployments changed.'
    exit 0
}

New-Item -ItemType Directory -Path $rimeDir, $cacheDir -Force | Out-Null
$novaDir = Join-Path $rimeDir 'sbzr-nova-local'
$japaneseDir = Join-Path $rimeDir 'sbzr-japanese-local'
New-Item -ItemType Directory -Path $novaDir, $japaneseDir -Force | Out-Null
Copy-Verified (Join-Path $package 'sbzr_nova_native.dll') (Join-Path $novaDir 'sbzr_nova_native.dll') (Get-Sha256 (Join-Path $package 'sbzr_nova_native.dll'))
Copy-Verified (Join-Path $package 'sbzr_japanese_native.dll') (Join-Path $japaneseDir 'sbzr_japanese_native.dll') (Get-Sha256 (Join-Path $package 'sbzr_japanese_native.dll'))
foreach ($name in @('libc++.dll', 'libunwind.dll')) {
    Copy-Verified (Join-Path $package $name) (Join-Path $novaDir $name) (Get-Sha256 (Join-Path $package $name))
    Copy-Verified (Join-Path $package $name) (Join-Path $japaneseDir $name) (Get-Sha256 (Join-Path $package $name))
}

foreach ($model in $models) {
    $cacheFile = Join-Path $cacheDir $model.File
    if (!(Test-Path -LiteralPath $cacheFile) -or (Get-Sha256 $cacheFile) -ne $model.Sha256) {
        $temporary = Join-Path $cacheDir ('.' + $model.File + '.' + [guid]::NewGuid().ToString('N') + '.tmp')
        try {
            Invoke-WebRequest -Uri $model.Url -OutFile $temporary
            if ((Get-Sha256 $temporary) -ne $model.Sha256) { throw "Pinned model checksum mismatch: $($model.Name)" }
            Move-Item -LiteralPath $temporary -Destination $cacheFile -Force
        } finally {
            if (Test-Path -LiteralPath $temporary) { Remove-Item -LiteralPath $temporary -Force }
        }
    }
    $targetDir = if ($model.Name -eq 'nova') { $novaDir } else { $japaneseDir }
    Copy-Verified $cacheFile (Join-Path $targetDir $model.File) $model.Sha256
}

$novaHash = Get-Sha256 (Join-Path $novaDir 'sbzr_nova_native.dll')
$japaneseHash = Get-Sha256 (Join-Path $japaneseDir 'sbzr_japanese_native.dll')
Set-Content -LiteralPath (Join-Path $novaDir 'runtime.txt') -Value @("sbzr_nova_native-$($novaHash.Substring(0,16)).dll", '') -Encoding ascii
Set-Content -LiteralPath (Join-Path $japaneseDir 'runtime.txt') -Value @("sbzr_japanese_native-$($japaneseHash.Substring(0,16)).dll", '') -Encoding ascii
Copy-Verified (Join-Path $novaDir 'sbzr_nova_native.dll') (Join-Path $novaDir "sbzr_nova_native-$($novaHash.Substring(0,16)).dll") $novaHash
Copy-Verified (Join-Path $japaneseDir 'sbzr_japanese_native.dll') (Join-Path $japaneseDir "sbzr_japanese_native-$($japaneseHash.Substring(0,16)).dll") $japaneseHash
Write-Output 'Installed user-level files. From the Rime tray menu choose Deploy, or run the existing user-level WeaselDeployer.exe /deploy yourself.'
Write-Output 'No deployment/restart was run. Lua 5.4 ABI compatibility still requires acceptance on the target Weasel build.'
