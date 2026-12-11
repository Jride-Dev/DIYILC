param([string]$SmokeFlag = '--phase86-smoke-test')
$ErrorActionPreference = 'Stop'
$buildRoot = [IO.Path]::GetFullPath((Split-Path $PSScriptRoot -Parent))
if ($buildRoot -ne 'F:\DIYILC' -or -not (Test-Path -LiteralPath (Join-Path $buildRoot '.git'))) { throw 'Build requires the source checkout F:\DIYILC' }
Set-Location -LiteralPath $buildRoot
$buildPython = Join-Path $buildRoot '.venv\Scripts\python.exe'
$buildId = [guid]::NewGuid().ToString('N')
$stageRoot = Join-Path $buildRoot ('build\staging-' + $buildId)
$workRoot = Join-Path $buildRoot ('build\work-' + $buildId)
$testRoot = Join-Path $buildRoot ('build\tests-' + $buildId)
$rollbackRoot = Join-Path $buildRoot ('build\rollback-' + $buildId)
$activeRoot = Join-Path $buildRoot 'dist\DIYILC'
$evidenceRoot = Join-Path $buildRoot 'docs\releases'
New-Item -ItemType Directory -Force -Path $evidenceRoot | Out-Null
$env:PYTHONPATH = Join-Path $buildRoot 'src'
function Remove-BuildDirectory([string]$target) {
    $resolved = [IO.Path]::GetFullPath($target)
    if (-not $resolved.StartsWith((Join-Path $buildRoot 'build\'), [StringComparison]::OrdinalIgnoreCase)) { throw "Unsafe cleanup target: $resolved" }
    if (Test-Path -LiteralPath $resolved) { Remove-Item -LiteralPath $resolved -Recurse -Force }
}
function Invoke-DistributionSmoke([string]$exe,[string]$output) {
    $process = Start-Process -FilePath $exe -ArgumentList @($SmokeFlag, $output) -PassThru -WindowStyle Hidden
    if (-not $process.WaitForExit(240000)) { $process.Kill(); throw 'Distribution smoke timed out (240 seconds)' }
    if ($process.ExitCode -ne 0) { throw "Distribution smoke failed: $output" }
    if (-not (Get-Content -LiteralPath $output -Raw | ConvertFrom-Json).success) { throw 'Distribution smoke reported failure' }
}
& $buildPython -m pytest -q --basetemp $testRoot --junitxml (Join-Path $evidenceRoot ($buildId + '-tests.xml'))
if ($LASTEXITCODE -ne 0) { throw 'Regression tests failed; active distribution untouched' }
& $buildPython scripts/write_build_info.py
if ($LASTEXITCODE -ne 0) { throw 'Build metadata generation failed; active distribution untouched' }
& $buildPython -m PyInstaller --noconfirm --distpath $stageRoot --workpath $workRoot scripts/windows.spec
if ($LASTEXITCODE -ne 0) { throw 'Candidate packaging failed; active distribution untouched' }
$candidate = Join-Path $stageRoot 'DIYILC'
$candidateExe = Join-Path $candidate 'DIYILC.exe'
$stageSmoke = Join-Path $evidenceRoot ($buildId + '-staged.json')
Invoke-DistributionSmoke $candidateExe $stageSmoke
if (-not (Test-Path -LiteralPath (Join-Path $candidate '_internal\diyilc\assets\phase7_sample.gltf'))) { throw 'Candidate required sample asset missing' }
foreach ($registryName in @('registry.json','phase82_registry.json','phase83_registry.json','phase84_registry.json')) {
    $registryPath = Join-Path $buildRoot ('src\diyilc\assets\production\' + $registryName)
    if (-not (Test-Path -LiteralPath $registryPath)) { continue }
    $assets = Get-Content -LiteralPath $registryPath -Raw | ConvertFrom-Json
    foreach ($asset in $assets.assets) {
        if (-not (Test-Path -LiteralPath (Join-Path $candidate ('_internal\diyilc\assets\production\' + $asset.file)))) { throw "Candidate asset missing: $($asset.file)" }
    }
}
$installed = $false
New-Item -ItemType Directory -Force -Path (Split-Path $activeRoot -Parent) | Out-Null
try {
    Get-Process DIYILC -ErrorAction SilentlyContinue | Where-Object { $_.Path -and ([IO.Path]::GetFullPath($_.Path)).StartsWith($activeRoot + '\',[StringComparison]::OrdinalIgnoreCase) } | ForEach-Object { $_.CloseMainWindow() | Out-Null; if (-not $_.WaitForExit(10000)) { throw 'Active application has not closed; candidate retained, active untouched' } }
    if (Test-Path -LiteralPath $activeRoot) { Move-Item -LiteralPath $activeRoot -Destination $rollbackRoot }
    Move-Item -LiteralPath $candidate -Destination $activeRoot
    $installed = $true
    $activeSmoke = Join-Path $evidenceRoot ($buildId + '-active.json')
    Invoke-DistributionSmoke (Join-Path $activeRoot 'DIYILC.exe') $activeSmoke
    $release = Join-Path $evidenceRoot ($buildId + '-release.json')
    & $buildPython scripts/release_record.py --output $release --smoke $activeSmoke --tests (Join-Path $evidenceRoot ($buildId + '-tests.xml'))
    if ($LASTEXITCODE -ne 0) { throw 'Release metadata verification failed' }
} catch {
    if ($installed -and (Test-Path -LiteralPath $activeRoot)) {
        $failedRoot = Join-Path $stageRoot 'failed-candidate'
        Move-Item -LiteralPath $activeRoot -Destination $failedRoot
    }
    if (Test-Path -LiteralPath $rollbackRoot) { Move-Item -LiteralPath $rollbackRoot -Destination $activeRoot }
    throw
}
Remove-BuildDirectory $rollbackRoot
Remove-BuildDirectory $stageRoot
Remove-BuildDirectory $workRoot
Remove-BuildDirectory $testRoot
Write-Output (Join-Path $activeRoot 'DIYILC.exe')
