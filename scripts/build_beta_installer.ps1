param(
    [Parameter(Mandatory=$true)][string]$ExpectedCommit,
    [string]$IsccPath='C:\Program Files\Inno Setup 7\ISCC.exe',
    [string]$InstallerTestReport,
    [string]$SigningCertificateThumbprint,
    [string]$SignToolPath,
    [string]$TimestampUrl,
    [string]$PreviousInstaller,
    [switch]$CompileOnly
)
$ErrorActionPreference='Stop'
$repoRoot=[IO.Path]::GetFullPath((Split-Path $PSScriptRoot -Parent))
if ($repoRoot -ne 'F:\DIYILC') { throw 'Use the existing F:\DIYILC checkout' }
Set-Location -LiteralPath $repoRoot
if (-not (Test-Path -LiteralPath $IsccPath)) { throw 'Inno Setup compiler unavailable. Install the official compiler and provide -IsccPath. No installer was built.' }
if (-not $CompileOnly -and -not $PreviousInstaller -and -not $InstallerTestReport) { throw 'Promotion requires an actual earlier installer for upgrade testing; provide -PreviousInstaller or a matching full acceptance report. Use -CompileOnly for a non-promotable candidate.' }
$commit=(& git rev-parse HEAD).Trim()
if ($commit -ne $ExpectedCommit) { throw 'Source revision differs from -ExpectedCommit' }
$dirty=@(& git status --porcelain --untracked-files=no -- src scripts installer tests docs/beta assets pyproject.toml)
$unexpectedInputs=@(& git ls-files --others --exclude-standard -- src scripts installer docs/beta assets/source)
if ($unexpectedInputs.Count) { throw ('Untracked packaging inputs must be reviewed first: '+($unexpectedInputs -join ', ')) }
if ($dirty.Count) { throw ('Release inputs must be committed first: '+($dirty -join ', ')) }
$python=Join-Path $repoRoot '.venv\Scripts\python.exe'
$env:PYTHONPATH=Join-Path $repoRoot 'src'
$version=(& $python -c 'import json;from diyilc.release_info import version_fields;print(json.dumps(version_fields()))' | ConvertFrom-Json)
if ($LASTEXITCODE -ne 0) { throw 'Cannot read authoritative application version' }
if ($SigningCertificateThumbprint -and (-not $SignToolPath -or -not (Test-Path -LiteralPath $SignToolPath))) { throw 'Configured signing requires an existing SignTool executable' }
# The permanent builder owns regression, candidate freeze, assets, rollback and active validation.
& (Join-Path $PSScriptRoot 'build_windows.ps1') -SmokeFlag '--phase88a-smoke-test'
if ($LASTEXITCODE -ne 0) { throw 'Permanent application build failed' }
$active=Get-Content docs/active_release.json -Raw | ConvertFrom-Json
if ($active.git_commit -ne $ExpectedCommit -or $active.application_version -ne $version.version -or -not $active.smoke.success) { throw 'Validated payload does not match intended source/version' }
$payload=Join-Path $repoRoot 'dist\DIYILC'
if ((Get-FileHash -LiteralPath (Join-Path $payload 'DIYILC.exe')).Hash -ne $active.sha256) { throw 'Validated payload executable changed after smoke testing' }
$buildToken=[guid]::NewGuid().ToString('N');$candidateRoot=Join-Path $repoRoot ('build\beta-installer-'+$buildToken)
New-Item -ItemType Directory -Path $candidateRoot | Out-Null
$installation=Join-Path $candidateRoot 'installation.json'
@{application_version=$version.version;source_commit=$ExpectedCommit;package_format='Inno Setup per-machine beta';signing_status='unsigned unless verified in release metadata'} | ConvertTo-Json | Set-Content -LiteralPath $installation -Encoding UTF8
$compileArguments=@(('/DAppVersion='+$version.version),('/DNumericVersion='+$version.windows_version),('/DReleaseOrder='+$version.release_order),('/DPayloadDir='+$payload),('/DOutputDir='+$candidateRoot),('/DIconFile='+(Join-Path $repoRoot 'src\diyilc\assets\branding\DIYILC.ico')),('/DBetaDocs='+(Join-Path $repoRoot 'docs\beta')),('/DInstallMetadata='+$installation),(Join-Path $repoRoot 'installer\DIYILC.iss'))
& $IsccPath @compileArguments | Tee-Object -FilePath (Join-Path $candidateRoot 'compile.log')
if ($LASTEXITCODE -ne 0) { throw 'Inno Setup compilation failed; existing validated installer untouched' }
$engineLine=Select-String -LiteralPath (Join-Path $candidateRoot 'compile.log') -Pattern '^Compiler engine version: (.+)$' | Select-Object -First 1
if (-not $engineLine) { throw 'Compiler engine version was not reported; candidate not promoted' }
$compilerVersion=$engineLine.Matches[0].Groups[1].Value
$name='DIYILC-Setup-'+$version.version+'-x64.exe';$candidate=Join-Path $candidateRoot $name
if (-not (Test-Path -LiteralPath $candidate)) { throw 'Inno Setup returned without an installer artifact' }
$signing='unsigned'
if ($SigningCertificateThumbprint) {
    $signArguments=@('sign','/sha1',$SigningCertificateThumbprint,'/fd','SHA256')
    if ($TimestampUrl) { $signArguments+=@('/tr',$TimestampUrl,'/td','SHA256') }
    & $SignToolPath @signArguments $candidate
    if ($LASTEXITCODE -ne 0 -or (Get-AuthenticodeSignature -FilePath $candidate).Status -ne 'Valid') { throw 'Trusted Authenticode verification failed; candidate not promoted' }
    $signing='valid Authenticode signature'
}
$hash=(Get-FileHash -LiteralPath $candidate).Hash
$metadata=@{application_version=$version.version;source_commit=$ExpectedCommit;built_at_utc=[DateTime]::UtcNow.ToString('o');installer_file=$name;installer_bytes=(Get-Item -LiteralPath $candidate).Length;sha256=$hash;compiler=$compilerVersion;signing_status=$signing;candidate_path=$candidate;promoted=$false;payload_sha256=$active.sha256;payload_distribution_bytes=$active.distribution_bytes;regression_tests=$active.regression_tests;portable_smoke=$active.smoke.success;installation_scope='per-machine';app_id='{584E2E42-532A-4508-924E-DF5700A695C8}'}
$metadata | ConvertTo-Json -Depth 20 | Set-Content -LiteralPath (Join-Path $candidateRoot 'candidate.json') -Encoding UTF8
# Actual installation testing is mandatory. A candidate is reviewable before administrator consent.
if (-not $InstallerTestReport -and $CompileOnly) {
    Write-Host "Candidate compiled at $candidate"
    Write-Host 'Run scripts/test_beta_installer.ps1 in an administrator PowerShell, then scripts/promote_beta_installer.ps1 with the candidate metadata and matching test report.'
    throw 'Installer compiled but NOT promoted: actual installer acceptance report is required.'
}
if (-not $InstallerTestReport) {
    $qaRoot=Join-Path $candidateRoot 'installation-acceptance'
    $qaScript=Join-Path $PSScriptRoot 'test_beta_installer.ps1'
    $qaArguments='-NoProfile -File "'+$qaScript+'" -Installer "'+$candidate+'" -ExpectedVersion "'+$version.version+'" -OutputDirectory "'+$qaRoot+'"'
    if ($PreviousInstaller) { $qaArguments+=' -PreviousInstaller "'+[IO.Path]::GetFullPath($PreviousInstaller)+'"' }
    $qaProcess=Start-Process -FilePath "$env:SystemRoot\System32\WindowsPowerShell\v1.0\powershell.exe" -Verb RunAs -ArgumentList $qaArguments -WindowStyle Hidden -PassThru
    if (-not $qaProcess.WaitForExit(900000) -or $qaProcess.ExitCode -ne 0) { throw 'Actual installer acceptance failed or timed out; existing installer untouched' }
    $InstallerTestReport=Join-Path $qaRoot 'installer-test.json'
}
& (Join-Path $PSScriptRoot 'promote_beta_installer.ps1') -CandidateMetadata (Join-Path $candidateRoot 'candidate.json') -InstallerTestReport $InstallerTestReport
