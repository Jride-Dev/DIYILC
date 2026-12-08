param([Parameter(Mandatory=$true)][string]$CandidateMetadata,[Parameter(Mandatory=$true)][string]$InstallerTestReport)
$ErrorActionPreference='Stop';$repoRoot=[IO.Path]::GetFullPath((Split-Path $PSScriptRoot -Parent))
if ($repoRoot -ne 'F:\DIYILC') { throw 'Promotion requires the permanent checkout' }
$candidate=Get-Content -LiteralPath $CandidateMetadata -Raw | ConvertFrom-Json
$tests=Get-Content -LiteralPath $InstallerTestReport -Raw | ConvertFrom-Json
if (-not $tests.success -or $tests.bootstrap_only -or $tests.installer -ne $candidate.sha256 -or $tests.expected_version -ne $candidate.application_version) { throw 'Actual installer acceptance does not match candidate; release untouched' }
if ('upgrade' -notin @($tests.tests | ForEach-Object { $_.scenario })) { throw 'Actual older-version upgrade evidence is required; same-version repair alone cannot promote a beta' }
if ((Get-FileHash -LiteralPath $candidate.candidate_path).Hash -ne $candidate.sha256) { throw 'Candidate hash changed; release untouched' }
$destination=Join-Path $repoRoot 'release';New-Item -ItemType Directory -Force -Path $destination | Out-Null
# Copy a verified candidate to a temporary filename on the target volume before atomic replacement.
$temporary=Join-Path $destination ($candidate.installer_file+'.candidate')
Copy-Item -LiteralPath $candidate.candidate_path -Destination $temporary
if ((Get-FileHash -LiteralPath $temporary).Hash -ne $candidate.sha256) { throw 'Candidate copy verification failed; release untouched' }
$finalPath=Join-Path $destination $candidate.installer_file
$installerBackup=$null
if (Test-Path -LiteralPath $finalPath) {
    $installerBackup=Join-Path $repoRoot ('build\installer-backup-'+[guid]::NewGuid().ToString('N')+'.exe')
    [IO.File]::Replace($temporary,$finalPath,$installerBackup)
} else { [IO.File]::Move($temporary,$finalPath) }
$candidate.promoted=$true;$candidate | Add-Member -NotePropertyName installer_acceptance -NotePropertyValue $tests
$candidate | ConvertTo-Json -Depth 40 | Set-Content -LiteralPath (Join-Path $destination 'release.json') -Encoding UTF8
($candidate.sha256+'  '+$candidate.installer_file) | Set-Content -LiteralPath (Join-Path $destination 'SHA256SUMS.txt') -Encoding ASCII
& (Join-Path $repoRoot '.venv\Scripts\python.exe') (Join-Path $PSScriptRoot 'write_beta_release_report.py')
if ($LASTEXITCODE -ne 0) { throw 'Installer validated, but release report generation failed; previous installer backup retained' }
if ($installerBackup) {
    $resolvedBackup=[IO.Path]::GetFullPath($installerBackup)
    if (-not $resolvedBackup.StartsWith((Join-Path $repoRoot 'build\'),[StringComparison]::OrdinalIgnoreCase)) { throw 'Unsafe backup cleanup target' }
    Remove-Item -LiteralPath $resolvedBackup -Force
}
Write-Host ('Validated installer promoted: '+(Join-Path $destination $candidate.installer_file))
