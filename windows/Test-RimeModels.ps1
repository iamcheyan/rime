[CmdletBinding()]
param(
    [string]$WeaselDll,
    [string]$RimeUserDir,
    [string]$SharedDataDir,
    [switch]$KeepWorkDir,
    [switch]$Interactive
)
$ErrorActionPreference = 'Stop'
$scriptRoot = Split-Path -Parent $PSCommandPath
$package = Join-Path $scriptRoot 'artifacts'
$smoke = Join-Path $package 'rime-model-smoke.exe'
if (!(Test-Path -LiteralPath $smoke -PathType Leaf)) { throw "Smoke executable missing: $smoke" }
if (!$WeaselDll) {
    foreach($view in @([Microsoft.Win32.RegistryView]::Registry64,[Microsoft.Win32.RegistryView]::Registry32)) {
        $base=[Microsoft.Win32.RegistryKey]::OpenBaseKey([Microsoft.Win32.RegistryHive]::LocalMachine,$view)
        try { $key=$base.OpenSubKey('Software\Rime\Weasel'); if($key){ foreach($name in @('WeaselRoot','InstallDir')) { $root=$key.GetValue($name); if($root -and (Test-Path (Join-Path $root 'rime.dll'))) { $WeaselDll=Join-Path $root 'rime.dll'; break } } } } finally { $base.Dispose() }
        if($WeaselDll){break}
    }
}
if(!$WeaselDll){throw 'Cannot locate Weasel rime.dll. Pass -WeaselDll.'}
if(!$RimeUserDir){$RimeUserDir=Join-Path $env:APPDATA 'Rime'}
if(!$SharedDataDir){$SharedDataDir=Join-Path (Split-Path -Parent $WeaselDll) 'data'}
$RimeUserDir=[IO.Path]::GetFullPath($RimeUserDir)
$SharedDataDir=[IO.Path]::GetFullPath($SharedDataDir)
if(!(Test-Path -LiteralPath $RimeUserDir -PathType Container)){throw "Rime user directory missing: $RimeUserDir"}
if(!(Test-Path -LiteralPath $SharedDataDir -PathType Container)){throw "Weasel shared data directory missing: $SharedDataDir"}
$timestamp=Get-Date -Format 'yyyyMMdd-HHmmss'
$work=Join-Path ([IO.Path]::GetTempPath()) "rime-model-smoke-$timestamp-$([guid]::NewGuid().ToString('N').Substring(0,8))"
$log=Join-Path $work 'model-diagnostic.log'
New-Item -ItemType Directory -Path $work | Out-Null
$env:RIME_MODEL_DIAGNOSTIC_LOG=$log
function Run-Model([string]$Name,[string]$Schema,[string]$Input,[string]$Option) {
    Write-Output "`n=== $Name / off ==="
    & $smoke $WeaselDll $RimeUserDir $SharedDataDir $Schema $Input $Option 0 2>&1
    $off=$LASTEXITCODE
    Write-Output "exit=$off"
    Write-Output "`n=== $Name / on ==="
    & $smoke $WeaselDll $RimeUserDir $SharedDataDir $Schema $Input $Option 1 2>&1
    $on=$LASTEXITCODE
    Write-Output "exit=$on"
    if($off -ne 0 -or $on -ne 0){throw "$Name smoke executable failed (off=$off,on=$on). See output above."}
    return [pscustomobject]@{ Name=$Name; Off=$off; On=$on }
}
try {
    Write-Output 'Rime model smoke test (real rime.dll + real model DLL + real GGUF)'
    if($Interactive) {
        Write-Output 'Starting interactive mode. Type :help for commands; type :demo zh or :demo ja for guided samples.'
        & $smoke $WeaselDll $RimeUserDir $SharedDataDir interactive
        $exit=$LASTEXITCODE
        if($exit -ne 0){throw "Interactive smoke process failed with exit code $exit."}
        if(Test-Path $log){Write-Output "`n=== model loader log ===";Get-Content -LiteralPath $log}
        return
    }
    Write-Output "Weasel DLL: $WeaselDll"
    Write-Output "Rime user: $RimeUserDir"
    Write-Output "Shared data: $SharedDataDir"
    $results = @()
    $results += Run-Model 'Chinese Nova' 'sbzr' 'rgnsdycivjzdkeyicjkksomy' 'sbzr_nova_on'
    $results += Run-Model 'Japanese Zenzai' 'jaroomaji' 'hashi' 'jp_gpt2_on'
    $logLines = if(Test-Path $log){ @(Get-Content -LiteralPath $log) } else { @() }
    Write-Output "`n=== model loader log ==="
    if($logLines.Count){$logLines|ForEach-Object{Write-Output $_}}else{Write-Output '<no diagnostic log was produced>'}
    foreach($result in $results){$prefix=if($result.Name -like 'Chinese*'){'model_load_ok'}else{'model_load_ok'};if(!($logLines -match $prefix)){Write-Warning "$($result.Name): no model_load_ok line; model was not proven loaded."}}
    if($logLines -notmatch 'score_ok'){Write-Warning 'No score_ok line was produced for either model. The Rime filter did not call a model score function, or the test input did not reach a scorable candidate batch.'}
    Write-Output "`nInterpretation: HOST_LOADED + CANDIDATE output proves Rime accepted the schema and produced candidates. model_load_ok/scorer_ready/score_ok prove native load and scoring. If the model is off/on but candidates are identical, that can be a legitimate no-rerank case; use the printed score/load errors first."
} finally {
    Remove-Item Env:RIME_MODEL_DIAGNOSTIC_LOG -ErrorAction SilentlyContinue
    if(!$KeepWorkDir -and (Test-Path $work)){Remove-Item -LiteralPath $work -Recurse -Force}
    elseif(Test-Path $work){Write-Output "Diagnostic log kept at: $work"}
}
