#Requires -Version 5.1
<#
.SYNOPSIS
Preview or remove ONLY the four audited Phase 8.6 build-artifact targets.
.DESCRIPTION
Default is read-only preview. Use -Delete from an administrator PowerShell.
-WhatIf and -Confirm are supported. No ACL changes, ownership changes, broad
wildcards, recursive deletion, source deletion, or security-policy changes.
The validated installer, development runtime, source and user projects are excluded.
#>
[CmdletBinding(SupportsShouldProcess=$true,ConfirmImpact='High')]
param([switch]$Delete)

function Get-CleanupHash([string]$path) {
 $stream=[IO.File]::OpenRead($path)
 $sha=[Security.Cryptography.SHA256]::Create()
 try { return [BitConverter]::ToString($sha.ComputeHash($stream)).Replace('-','') }
 finally { $sha.Dispose(); $stream.Dispose() }
}
$ErrorActionPreference='Stop'
$cleanupRoot='F:\DIYILC'
$buildRoot=Join-Path $cleanupRoot 'build'
$manifestPath=Join-Path $PSScriptRoot 'cleanup_phase8_6_manifest.json'
$expectedManifestHash='1C477F6921A7F6F8986BD3F12B20C8B1CD892EEBBFFE24810D0677052059F0F3'
$allowedTargets=@(
 'F:\DIYILC\build\beta-installer-42322046ca114ad2a3e33b9df64be355',
 'F:\DIYILC\build\phase86\sandbox-native\native-input',
 'F:\DIYILC\build\phase86\bootstrap\DIYILC-Setup-0.8.5.3-alpha.1-x64.exe',
 'F:\DIYILC\build\phase86\bootstrap-final\DIYILC-Setup-0.8.5.3-alpha.1-x64.exe'
)
if ([IO.Path]::GetFullPath((Split-Path $PSScriptRoot -Parent)) -ne $cleanupRoot) { throw 'Run the script from the existing F:\DIYILC\scripts folder.' }
if ((Get-CleanupHash $manifestPath) -ne $expectedManifestHash) { throw 'Cleanup manifest changed. Stop and obtain a new reviewed audit.' }
$manifest=Get-Content -LiteralPath $manifestPath -Raw | ConvertFrom-Json
if (@($manifest.targets).Count -ne $allowedTargets.Count) { throw 'Unexpected cleanup target count.' }

function Assert-NoLink([string]$path) {
 $cursor=$path
 while ($cursor) {
  if (Test-Path -LiteralPath $cursor) {
   $item=Get-Item -LiteralPath $cursor -Force
   if ($item.Attributes -band [IO.FileAttributes]::ReparsePoint) { throw "Reparse point/junction refused: $cursor" }
  }
  $parent=Split-Path $cursor -Parent
  if ($parent -eq $cursor) { break }
  $cursor=$parent
 }
}
function Get-AuditedTree([string]$path) {
 Assert-NoLink $path
 $files=[Collections.Generic.List[object]]::new()
 $directories=[Collections.Generic.List[string]]::new()
 $queue=[Collections.Generic.Queue[string]]::new()
 if (-not (Get-Item -LiteralPath $path -Force).PSIsContainer) { $files.Add((Get-Item -LiteralPath $path -Force)) }
 else {
  $queue.Enqueue($path)
  while ($queue.Count) {
   $directory=$queue.Dequeue();$directories.Add($directory)
   foreach ($item in Get-ChildItem -LiteralPath $directory -Force) {
    if ($item.Attributes -band [IO.FileAttributes]::ReparsePoint) { throw "Link/junction refused: $($item.FullName)" }
    if ($item.PSIsContainer) { $queue.Enqueue($item.FullName) } else { $files.Add($item) }
    if ($files.Count+$directories.Count -gt 100000) { throw 'Unexpectedly large directory tree. Re-audit required.' }
   }
  }
 }
 return @{files=$files;directories=$directories}
}
function Assert-Matches($target) {
 $path=[IO.Path]::GetFullPath($target.path)
 if ($path -notin $allowedTargets -or -not $path.StartsWith($buildRoot+'\',[StringComparison]::OrdinalIgnoreCase)) { throw "Non-allowlisted target refused: $path" }
 if (-not (Test-Path -LiteralPath $path)) { return $null }
 $tree=Get-AuditedTree $path
 $isDirectory=(Get-Item -LiteralPath $path -Force).PSIsContainer
 if (($target.kind -eq 'directory') -ne $isDirectory) { throw "Artifact type changed: $path" }
 if ($tree.files.Count -ne @($target.files).Count) { throw "Files added/removed since audit: $path" }
 foreach ($expected in $target.files) {
  $relative=[string]$expected.relative_path
  if ([IO.Path]::IsPathRooted($relative) -or @($relative -split '[/\\]') -contains '..') { throw 'Invalid manifest relative path.' }
  $file=if ($isDirectory) { Join-Path $path $relative } else { $path }
  $resolved=[IO.Path]::GetFullPath($file)
  if ($isDirectory -and -not $resolved.StartsWith($path+'\',[StringComparison]::OrdinalIgnoreCase)) { throw 'Manifest path escaped target.' }
  Assert-NoLink $resolved
  $item=Get-Item -LiteralPath $resolved -Force
  if ($item.PSIsContainer -or $item.Length -ne $expected.bytes -or (Get-CleanupHash $resolved) -ne $expected.sha256) { throw "Artifact changed; deletion refused: $resolved" }
 }
 return $tree
}
$installer=Join-Path $cleanupRoot 'release\DIYILC-Setup-0.9.0-beta.1-x64.exe'
$runtime=Join-Path $cleanupRoot 'dist\DIYILC\DIYILC.exe'
if ((Get-CleanupHash $installer) -ne $manifest.installer_sha256 -or (Get-CleanupHash $runtime) -ne $manifest.portable_sha256) { throw 'Validated release/runtime changed. Re-audit before cleanup.' }

# Validate ALL trees before deleting any file.
$totalBytes=[long]0
foreach ($target in $manifest.targets) {
 $null=Assert-Matches $target
 if (Test-Path -LiteralPath $target.path) {
  $bytes=[long]0;foreach ($file in $target.files) { $bytes+=[long]$file.bytes };$totalBytes+=$bytes
  Write-Host ("{0}  ({1:N0} bytes)" -f $target.path,$bytes)
 } else { Write-Host ("Already absent: "+$target.path) }
}
Write-Host ("Audited total currently present: {0:N0} bytes" -f $totalBytes)
if (-not $Delete) {
 Write-Host 'PREVIEW ONLY. To delete, run this script as administrator with -Delete.'
 Write-Host 'For a second preview of deletion actions: add -Delete -WhatIf.'
 return
}
if (-not $WhatIfPreference) {
 $identity=[Security.Principal.WindowsIdentity]::GetCurrent()
 if (-not ([Security.Principal.WindowsPrincipal]$identity).IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)) { throw 'Open PowerShell as administrator and run with -Delete. No elevation is attempted automatically.' }
}
$results=[Collections.Generic.List[object]]::new()
try {
 foreach ($target in $manifest.targets) {
  if (-not (Test-Path -LiteralPath $target.path)) { continue }
  if (-not $PSCmdlet.ShouldProcess($target.path,'Delete only manifest-matched generated files; remove only empty directories')) { continue }
  $tree=Assert-Matches $target
  foreach ($file in $tree.files) {
   # Recheck immediately; never delete new/unlisted files, even if the folder changes.
   Assert-NoLink $file.FullName
   $relative=if ($target.kind -eq 'directory') { $file.FullName.Substring($target.path.Length+1).Replace('\','/') } else { $file.Name }
   $expected=@($target.files | Where-Object { $_.relative_path -eq $relative })
   if ($expected.Count -ne 1 -or (Get-CleanupHash $file.FullName) -ne $expected[0].sha256) { throw "File changed during cleanup: $($file.FullName)" }
   Remove-Item -LiteralPath $file.FullName -Force
   $results.Add(@{path=$file.FullName;status='removed'})
  }
  foreach ($directory in ($tree.directories | Sort-Object Length -Descending)) {
   Assert-NoLink $directory
   if (@(Get-ChildItem -LiteralPath $directory -Force).Count -eq 0) { Remove-Item -LiteralPath $directory }
   else { Write-Warning "Non-empty directory retained: $directory" }
  }
 }
} finally {
 if (-not $WhatIfPreference) {
  $logDirectory=Join-Path $buildRoot 'cleanup-reports'
  New-Item -ItemType Directory -Force -Path $logDirectory | Out-Null
  $log=Join-Path $logDirectory ('phase8_6-'+[guid]::NewGuid().ToString('N')+'.json')
  @{timestamp_utc=[DateTime]::UtcNow.ToString('o');removed_files=$results;targets=$allowedTargets} | ConvertTo-Json -Depth 8 | Set-Content -LiteralPath $log -Encoding UTF8
  Write-Host ("Cleanup report: "+$log)
 }
}
