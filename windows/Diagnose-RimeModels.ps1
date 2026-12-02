[CmdletBinding()]
param(
    [string]$WeaselDll,
    [switch]$Json,
    [switch]$IncludeEnvironment
)
$ErrorActionPreference = 'Stop'
$scriptRoot = Split-Path -Parent $PSCommandPath
$package = Join-Path $scriptRoot 'artifacts'
$checks = [Collections.Generic.List[object]]::new()
$findings = [Collections.Generic.List[string]]::new()

function Add-Check([string]$Name,[string]$Status,[string]$Detail,[string]$Next='') {
    $checks.Add([pscustomobject]@{ name=$Name; status=$Status; detail=$Detail; next=$Next })
    if ($Status -eq 'FAIL' -and $Next) { $findings.Add($Next) }
}
function Get-Sha256([string]$Path) { (Get-FileHash -LiteralPath $Path -Algorithm SHA256).Hash.ToLowerInvariant() }
function Get-PeInfo([string]$Path) {
    $stream = [IO.File]::OpenRead($Path)
    try {
        $reader = [IO.BinaryReader]::new($stream)
        if ([Text.Encoding]::ASCII.GetString($reader.ReadBytes(2)) -ne 'MZ') { throw 'not an MZ file' }
        $stream.Position = 0x3c; $peOffset = $reader.ReadInt32(); $stream.Position = $peOffset
        if ([Text.Encoding]::ASCII.GetString($reader.ReadBytes(4)) -ne "PE`0`0") { throw 'invalid PE signature' }
        $machine = $reader.ReadUInt16(); $stream.Position = $peOffset + 20; $optionalSize = $reader.ReadUInt16(); $optionalOffset = $peOffset + 24
        $stream.Position = $optionalOffset; $magic = $reader.ReadUInt16()
        $directoryOffset = if ($magic -eq 0x10b) { $optionalOffset + 96 } elseif ($magic -eq 0x20b) { $optionalOffset + 112 } else { throw 'unsupported PE optional header' }
        $stream.Position = $optionalOffset + 64; $headersSize = $reader.ReadUInt32(); $stream.Position = $directoryOffset; $exportRva = $reader.ReadUInt32()
        if (!$exportRva) { return [pscustomobject]@{ Machine=$machine; Exports=@(); Imports=@() } }
        $stream.Position = $peOffset + 6; $sectionCount = $reader.ReadUInt16(); $sectionTable = $optionalOffset + $optionalSize; $sections=@()
        for ($i=0; $i -lt $sectionCount; $i++) { $stream.Position=$sectionTable+40*$i+8; $vs=$reader.ReadUInt32();$va=$reader.ReadUInt32();$rs=$reader.ReadUInt32();$rp=$reader.ReadUInt32();$sections += [pscustomobject]@{VA=$va;VSize=$vs;Raw=$rs;Ptr=$rp} }
        $rvaToOffset = { param([uint32]$Rva) if($Rva -lt $headersSize){return [int64]$Rva};foreach($section in $sections){$span=[Math]::Max([double]$section.VSize,[double]$section.Raw);if($Rva -ge $section.VA -and $Rva -lt ($section.VA+$span)){return [int64]($section.Ptr+$Rva-$section.VA)}};throw ('unmapped RVA 0x{0:x}' -f $Rva) }
        $exportOffset=&$rvaToOffset $exportRva;$stream.Position=$exportOffset+24;$nameCount=$reader.ReadUInt32();$stream.Position=$exportOffset+32;$namesOffset=&$rvaToOffset $reader.ReadUInt32();$exports=@()
        for($i=0;$i -lt $nameCount;$i++){$stream.Position=$namesOffset+4*$i;$nameRva=$reader.ReadUInt32();$stream.Position=&$rvaToOffset $nameRva;$bytes=[Collections.Generic.List[byte]]::new();while(($b=$reader.ReadByte())-ne 0){$bytes.Add($b)};$exports += [Text.Encoding]::ASCII.GetString($bytes.ToArray())}
        return [pscustomobject]@{ Machine=$machine; Exports=$exports; Imports=@() }
    } finally { $stream.Dispose() }
}
function Get-RimeRoot {
    if (!$env:APPDATA) { return $null }
    $default=[IO.Path]::GetFullPath((Join-Path $env:APPDATA 'Rime')).TrimEnd('\')
    $registered=$null
    try{$registered=(Get-ItemProperty -LiteralPath 'HKCU:\Software\Rime\Weasel' -Name RimeUserDir -ErrorAction Stop).RimeUserDir}catch{}
    if($registered){return [IO.Path]::GetFullPath([Environment]::ExpandEnvironmentVariables($registered)).TrimEnd('\')}
    return $default
}
function Test-File([string]$Name,[string]$Path,[string]$Expected='') {
    if(!(Test-Path -LiteralPath $Path -PathType Leaf)){Add-Check $Name 'FAIL' "missing: $Path" 'Re-run the matching installer and check its output.';return}
    if($Expected){$actual=Get-Sha256 $Path;if($actual -ne $Expected){Add-Check $Name 'FAIL' "SHA-256 mismatch: $Path ($actual)" 'Do not overwrite manually; re-run the matching installer.';return}}
    Add-Check $Name 'PASS' $Path
}
function Find-HostDll {
    if($WeaselDll){return [IO.Path]::GetFullPath($WeaselDll)}
    foreach($view in @([Microsoft.Win32.RegistryView]::Registry64,[Microsoft.Win32.RegistryView]::Registry32)){$base=[Microsoft.Win32.RegistryKey]::OpenBaseKey([Microsoft.Win32.RegistryHive]::LocalMachine,$view);try{$key=$base.OpenSubKey('Software\Rime\Weasel');if($key){foreach($name in @('WeaselRoot','InstallDir')){$root=$key.GetValue($name);if($root -and (Test-Path (Join-Path $root 'rime.dll'))){return Join-Path $root 'rime.dll'}}}}finally{$base.Dispose()}}
    return $null
}

$root=Get-RimeRoot
if(!$root){Add-Check 'Rime user directory' 'FAIL' 'APPDATA is unavailable.' 'Run this script in a normal Weasel user session.'}else{Add-Check 'Rime user directory' 'PASS' $root}
$admin=([Security.Principal.WindowsPrincipal]::new([Security.Principal.WindowsIdentity]::GetCurrent())).IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)
Add-Check 'Non-elevated session' ($(if($admin){'WARN'}else{'PASS'})) ($(if($admin){'The shell is elevated; this diagnostic is read-only, but installation scripts must run unelevated.'}else{'Normal user session.'})) 'Close the elevated shell and run diagnostic/installer from a normal PowerShell.'
$hostDll=Find-HostDll
if(!$hostDll){Add-Check 'Weasel rime.dll' 'FAIL' 'Cannot locate Weasel rime.dll from HKLM registry.' 'Pass -WeaselDll C:\path\to\rime.dll, or verify Weasel is installed.'}else{try{$hostInfo=Get-PeInfo $hostDll;if($hostInfo.Machine -ne 0x8664){Add-Check 'Weasel x64 architecture' 'FAIL' ('Machine=0x{0:x4}' -f $hostInfo.Machine) 'This package contains x64 modules; install/use x64 Weasel.'}else{Add-Check 'Weasel x64 architecture' 'PASS' $hostDll};$required=@('lua_createtable','lua_getfield','lua_newuserdatauv','lua_pushcclosure','lua_pushnil','lua_pushnumber','lua_pushvalue','lua_rawgeti','lua_rawlen','lua_rawseti','lua_setfield','lua_setmetatable','lua_settop','lua_tolstring','lua_touserdata');$missing=@($required|Where-Object{$hostInfo.Exports -notcontains $_});if($missing.Count){Add-Check 'Lua 5.4 exports' 'FAIL' ('Missing: '+($missing -join ', ')) 'This DLL was built for Lua 5.4; use a matching Weasel build or rebuild the module for the host ABI.'}else{Add-Check 'Lua 5.4 exports' 'PASS' 'All required Lua exports are present.'}}catch{Add-Check 'Weasel PE inspection' 'FAIL' $_.Exception.Message 'Pass a valid Windows Weasel rime.dll with -WeaselDll.'}}

$models=@(
 @{Name='Nova model';Dir='sbzr-nova-local';Model='gpt2.gguf';Dll='sbzr_nova_native';Entry='luaopen_sbzr_nova_native';ModelSha='b72e0c8728e05454677373c700aba7860c8595c589d73b39683e3de2671708e3';DllSha='a536f609f495f2e0b5769331984ba965a0836089c1cf32a90211ad1cc3d94f18'},
 @{Name='Zenz model';Dir='sbzr-japanese-local';Model='model.gguf';Dll='sbzr_japanese_native';Entry='luaopen_sbzr_japanese_native';ModelSha='29c223d4c23327b80fd13ebb5ab2555057a46317997d5da391584ffbef0db673';DllSha='5a4d755cc192ee6365a2d0804811b8c0780cc29ed5615ada5115907678d27b83'}
)
foreach($m in $models) {
    $dir = if($root) { Join-Path $root $m.Dir } else { '' }
    if(!$dir) { continue }
    Test-File "$($m.Name) model" (Join-Path $dir $m.Model) $m.ModelSha
    $manifest = Join-Path $dir 'runtime.txt'
    Test-File "$($m.Name) runtime manifest" $manifest
    if(Test-Path $manifest) {
        $line = Get-Content -LiteralPath $manifest -TotalCount 1
        if($line -notmatch ("^"+$m.Dll+'-[0-9a-f]{16}\.dll$')) {
            Add-Check "$($m.Name) manifest module" 'FAIL' "Unexpected first line: $line" 'Re-run the matching installer.'
        } else {
            $dllPath = Join-Path $dir $line
            Test-File "$($m.Name) native DLL" $dllPath $m.DllSha
            try {
                $info = Get-PeInfo $dllPath
                if($info.Machine -ne 0x8664 -or $info.Exports -notcontains $m.Entry) { Add-Check "$($m.Name) DLL entry" 'FAIL' 'Wrong architecture or missing Lua entry point.' 'Use the matching x64 package.' }
                else { Add-Check "$($m.Name) DLL entry" 'PASS' $m.Entry }
            } catch { Add-Check "$($m.Name) DLL inspection" 'FAIL' $_.Exception.Message 'Replace the native DLL with the package copy.' }
        }
    }
    foreach($runtime in @('libc++.dll','libunwind.dll')) { Test-File "$($m.Name) $runtime" (Join-Path $dir $runtime) }
}

$logCandidates=@();if($env:LOCALAPPDATA){$logCandidates += Join-Path $env:LOCALAPPDATA 'Rime'};if($root){$logCandidates += Join-Path $root 'log';$logCandidates += Join-Path $root 'logs'}
$logs=@($logCandidates|Where-Object{Test-Path $_}|ForEach-Object{Get-ChildItem -LiteralPath $_ -Recurse -File -Include *.log -ErrorAction SilentlyContinue}|Sort-Object LastWriteTime -Descending|Select-Object -First 15)
if($logs.Count){$hits=@($logs|Select-String -Pattern 'lua|sbzr_nova|japanese|zenz|load|dll|error|failed' -CaseSensitive:$false -ErrorAction SilentlyContinue|Select-Object -Last 30);if($hits.Count){Add-Check 'Rime log evidence' 'INFO' (($hits|ForEach-Object{"$($_.Path):$($_.LineNumber): $($_.Line.Trim())"}) -join "`n") 'If logs say module load failed, fix that before testing candidate order.'}else{Add-Check 'Rime log evidence' 'INFO' 'Logs found, but no model-related lines.' 'Enable the model and reproduce once; this script cannot prove ranking from a switch alone.'}}else{Add-Check 'Rime log evidence' 'INFO' 'No readable Rime log found.' 'The current Lua filters are silent by default; compare candidates with the model off/on.'}

$report=[pscustomobject]@{ generatedAt=(Get-Date).ToString('o'); user=$env:USERNAME; checks=$checks; findings=$findings; note='Read-only diagnostic. It checks files, hashes, PE exports and paths; it cannot prove model inference without a Windows Weasel runtime trace or a candidate A/B change.' }
if($Json){$report|ConvertTo-Json -Depth 5}else{Write-Output 'Rime Windows model diagnostic (read-only)';Write-Output '========================================';foreach($c in $checks){Write-Output ("[{0}] {1}: {2}" -f $c.status,$c.name,$c.detail);if($c.next -and $c.status -in @('FAIL','WARN','INFO')){Write-Output ('      Next: '+$c.next)}};Write-Output '';Write-Output $report.note}
if(@($checks|Where-Object status -eq 'FAIL').Count){exit 2}else{exit 0}
