param([Parameter(Mandatory=$true)][string]$Installer,[Parameter(Mandatory=$true)][string]$ExpectedVersion)
$ErrorActionPreference='Stop'
$repoRoot=[IO.Path]::GetFullPath((Split-Path $PSScriptRoot -Parent))
if ($repoRoot -ne 'F:\DIYILC') { throw 'Use the permanent checkout' }
$Installer=(Resolve-Path -LiteralPath $Installer).Path
if (-not (Get-Command wsb.exe -ErrorAction SilentlyContinue)) { throw 'The modern Windows Sandbox CLI is unavailable; clean-machine acceptance was not performed' }
$existing=(& wsb.exe list --raw | Out-String | ConvertFrom-Json).WindowsSandboxEnvironments
if (@($existing).Count) { throw 'Existing Sandbox environments were left untouched. Close them yourself before creating a disposable beta test.' }
$token=[guid]::NewGuid().ToString('N');$root=Join-Path $repoRoot ('build\sandbox-'+$token);$outputFolder=Join-Path $root 'output'
New-Item -ItemType Directory -Path $outputFolder | Out-Null
$config='<Configuration><Networking>Disable</Networking><ClipboardRedirection>Disable</ClipboardRedirection><AudioInput>Disable</AudioInput><VideoInput>Disable</VideoInput><PrinterRedirection>Disable</PrinterRedirection><MemoryInMB>8192</MemoryInMB><MappedFolders><MappedFolder><HostFolder>'+[Security.SecurityElement]::Escape($outputFolder)+'</HostFolder><SandboxFolder>C:\QAOutput</SandboxFolder><ReadOnly>false</ReadOnly></MappedFolder></MappedFolders></Configuration>'
$config | Set-Content -LiteralPath (Join-Path $root 'test.wsb') -Encoding UTF8
$created=& wsb.exe start --config $config --raw | Out-String | ConvertFrom-Json
$environmentId=$created.Id
if (-not $environmentId) {
 $current=(& wsb.exe list --raw | Out-String | ConvertFrom-Json).WindowsSandboxEnvironments
 if (@($current).Count -ne 1) { throw 'Could not uniquely identify the new Sandbox; no environment was stopped' }
 $environmentId=@($current)[0].Id
}
try {
 & wsb.exe connect --id $environmentId
 Start-Sleep -Seconds 5
 & (Join-Path $PSScriptRoot 'test_beta_sandbox_native.ps1') -Installer $Installer -SandboxId $environmentId -OutputDirectory (Join-Path $root 'acceptance') -MappedOutputDirectory $outputFolder
 $smoke=Get-Content -LiteralPath (Join-Path $outputFolder 'clean-installed.json') -Raw | ConvertFrom-Json
 if (-not $smoke.success -or $smoke.build.application_version -ne $ExpectedVersion) { throw 'Clean guest release/version acceptance failed' }
 Write-Host ('Actual clean Windows acceptance passed. Evidence: '+$root)
} finally { & wsb.exe stop --id $environmentId }
