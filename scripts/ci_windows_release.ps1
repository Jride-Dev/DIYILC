param([Parameter(Mandatory=$true)][string]$IsccPath)
$ErrorActionPreference='Stop'
$root=[IO.Path]::GetFullPath((Split-Path $PSScriptRoot -Parent))
if ($env:GITHUB_ACTIONS -ne 'true' -or $env:RUNNER_ENVIRONMENT -ne 'github-hosted' -or $root -ne 'F:\DIYILC') { throw 'Run only on a disposable GitHub-hosted Windows runner at F:\DIYILC' }
Set-Location -LiteralPath $root
$output=Join-Path $root 'build\ci-release'
New-Item -ItemType Directory -Force -Path $output | Out-Null
$commit=(& git rev-parse HEAD).Trim()
& "$PSScriptRoot\build_beta_installer.ps1" -ExpectedCommit $commit -IsccPath $IsccPath -CandidateOnly
if ($LASTEXITCODE -ne 0) { throw 'Application/installer candidate build failed' }
$candidates=@(Get-ChildItem build\beta-installer-*\candidate.json)
if ($candidates.Count -ne 1) { throw 'Expected exactly one fresh installer candidate' }
$candidate=Get-Content $candidates[0].FullName -Raw | ConvertFrom-Json
$installer=Join-Path $output $candidate.installer_file
Copy-Item -LiteralPath $candidate.candidate_path -Destination $installer
if ((Get-FileHash $installer).Hash -ne $candidate.sha256) { throw 'Installer copy hash mismatch' }
# Immutable older public release: used for actual upgrade/downgrade testing only.
$previous=Join-Path $root 'build\previous-beta2.exe'
Invoke-WebRequest 'https://github.com/Jride-Dev/DIYILC/releases/download/v0.9.0-beta.2/DIYILC-Setup-0.9.0-beta.2-x64.exe' -OutFile $previous
if ((Get-FileHash $previous).Hash -ne '845D92D9D142A40D896836F1FA1C22AE7F9F98F480E8A2F86CD8E2F7FF47F534') { throw 'Previous installer hash mismatch' }
$beta4=Join-Path $root 'build\previous-beta4.exe'
Invoke-WebRequest 'https://github.com/Jride-Dev/DIYILC/releases/download/v0.9.0-beta.4/DIYILC-Setup-0.9.0-beta.4-x64.exe' -OutFile $beta4
if ((Get-FileHash $beta4).Hash -ne '6C4EAAFC31DDD1746102479B9296270625763CC21D094F4CA0797D86EFA81579') { throw 'Beta.4 seed hash mismatch' }
& "$PSScriptRoot\test_beta_installer.ps1" -Beta4Installer $beta4 -Installer $installer -ExpectedVersion $candidate.application_version -PreviousInstaller $previous -OutputDirectory "$root\build\ci-installer-acceptance"
$acceptance=Get-Content "$root\build\ci-installer-acceptance\installer-test.json" -Raw | ConvertFrom-Json
if (-not $acceptance.success -or $acceptance.bootstrap_only -or $acceptance.installer -ne $candidate.sha256 -or 'upgrade' -notin @($acceptance.tests.scenario)) { throw 'Full installer/upgrade acceptance did not pass' }
$zip=Join-Path $output ('DIYILC-Portable-'+$candidate.application_version+'-x64.zip')
Compress-Archive -LiteralPath "$root\dist\DIYILC" -DestinationPath $zip -CompressionLevel Optimal
$expanded=Join-Path $root 'build\ci portable extracted'
Expand-Archive -LiteralPath $zip -DestinationPath $expanded
# Compare every extracted payload file before executing the extracted copy.
$original=@(Get-ChildItem "$root\dist\DIYILC" -File -Recurse)
if (@($original | Where-Object { $_.Name -in @('mesadrv.dll','opengl32.dll','libgallium_wgl.dll') }).Count) { throw 'CI-only Mesa driver must not be bundled in the release payload' }
$extracted=@(Get-ChildItem "$expanded\DIYILC" -File -Recurse)
if ($original.Count -ne $extracted.Count) { throw 'Portable archive file count mismatch' }
foreach($file in $original) {
    $relative=[IO.Path]::GetRelativePath("$root\dist",$file.FullName)
    if ((Get-FileHash $file.FullName).Hash -ne (Get-FileHash (Join-Path $expanded $relative)).Hash) { throw "Portable payload mismatch: $relative" }
}
$env:PYTHONPATH='';$env:PYTHONHOME=''
$smoke=Join-Path $output 'portable-smoke.json'
$probe=Start-Process "$expanded\DIYILC\DIYILC.exe" -WorkingDirectory "$expanded\DIYILC" -ArgumentList @('--phase9-smoke-test',$smoke) -WindowStyle Hidden -PassThru
if (-not $probe.WaitForExit(240000)) { $probe.Kill();throw 'Extracted portable smoke timed out' }
$portable=Get-Content $smoke -Raw|ConvertFrom-Json
if ($probe.ExitCode -ne 0 -or -not $portable.success -or $portable.build.application_version -ne $candidate.application_version -or $portable.build.source_commit -ne $commit) { throw 'Extracted portable smoke failed' }
if ($portable.assembly.steps -ne 10 -or $portable.output_networks.inspection_steps -ne 7 -or -not $portable.output_networks.project_unchanged) { throw 'Portable Phase 9 acceptance incomplete' }
$hashes=@($installer,$zip)|ForEach-Object { (Get-FileHash $_).Hash+'  '+[IO.Path]::GetFileName($_) }
$hashes | Set-Content "$output\SHA256SUMS.txt" -Encoding ascii
Copy-Item "$root\build\ci-installer-acceptance\installer-test.json" "$output\installer-test.json"
Copy-Item "$root\docs\active_release.json" "$output\application-build.json"
@{source_commit=$commit;run_url="https://github.com/$env:GITHUB_REPOSITORY/actions/runs/$env:GITHUB_RUN_ID";installer=$candidate.installer_file;portable=[IO.Path]::GetFileName($zip);signing_status='unsigned';installer_acceptance=$true;portable_extracted_smoke=$true;payload_file_count=$original.Count} | ConvertTo-Json | Set-Content "$output\validation.json"
@'
The installer is the primary download and upgrades the existing beta installation.
The portable ZIP is optional. You need only ONE format.
Extract the entire portable ZIP to %LOCALAPPDATA%\Programs\DIYILC-Portable
and run %LOCALAPPDATA%\Programs\DIYILC-Portable\DIYILC\DIYILC.exe.
Keep the _internal folder beside the executable; save projects outside that folder.
These CI candidates are unsigned, not an automatically published release.
'@ | Set-Content "$output\README.txt"
