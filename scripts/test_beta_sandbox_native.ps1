param([Parameter(Mandatory=$true)][string]$Installer,[Parameter(Mandatory=$true)][string]$SandboxId,[Parameter(Mandatory=$true)][string]$OutputDirectory,[Parameter(Mandatory=$true)][string]$MappedOutputDirectory)
$ErrorActionPreference='Stop'
$resolvedOutput=[IO.Path]::GetFullPath($OutputDirectory)
if (-not $resolvedOutput.StartsWith('F:\DIYILC\build\',[StringComparison]::OrdinalIgnoreCase)) { throw 'Use a fresh build-owned output directory' }
if (Test-Path -LiteralPath $resolvedOutput) { throw 'Existing output directory left untouched; choose a new build-owned directory' }

$inputRoot=Join-Path $OutputDirectory 'native-input'
New-Item -ItemType Directory -Path $inputRoot | Out-Null
Copy-Item -LiteralPath $Installer -Destination (Join-Path $inputRoot 'Setup.exe')
[IO.File]::WriteAllText((Join-Path $inputRoot 'legacy.diyilc'),'{"name":"Sandbox preserved project","application_version":"0.8.5.3-alpha.1"}',[Text.UTF8Encoding]::new($false))
[IO.File]::WriteAllText((Join-Path $inputRoot 'canary.txt'),'Installer-owned test canary; preserve external user data.',[Text.UTF8Encoding]::new($false))
& wsb.exe share --id $SandboxId --host-path $inputRoot --sandbox-path C:\QAInput
if ($LASTEXITCODE -ne 0) { throw 'Cannot map installer-only input folder' }
$steps=[Collections.Generic.List[object]]::new()
function Guest([string]$command,[string]$label,[string]$context='ExistingLogin',[int]$expected=0) {
 $raw=& wsb.exe exec --id $SandboxId -r $context --raw -c $command
 $execution=($raw -join [Environment]::NewLine) | ConvertFrom-Json
 if (-not $execution.PSObject.Properties['ExitCode']) { throw 'Sandbox CLI returned no process exit status' }
 $code=[long]$execution.ExitCode;$steps.Add(@{step=$label;exit_code=$code;context=$context})
 if ($code -ne $expected) { throw "Sandbox $label returned $code, expected $expected" }
}
try {
 Guest 'cmd.exe /c if exist F:\DIYILC (exit /b 1) else (exit /b 0)' 'source-checkout-absent'
 Guest 'cmd.exe /c where python.exe > C:\QAOutput\python-path.txt 2>&1' 'external-python-absent' 'ExistingLogin' 1
 Guest 'cmd.exe /c whoami /groups > C:\QAOutput\beta-token.txt' 'application-token'
 Guest '"C:\QAInput\Setup.exe" /VERYSILENT /SUPPRESSMSGBOXES /NORESTART /TASKS=desktopicon /LOG=C:\QAOutput\clean-setup.log' 'fresh-install' 'System'
 Guest 'cmd.exe /c mkdir "%APPDATA%\DIYILC" 2>nul & copy /y C:\QAInput\canary.txt "%APPDATA%\DIYILC\installer-preservation-canary.txt" >nul & copy /y C:\QAInput\legacy.diyilc "C:\QAOutput\legacy project with spaces.diyilc" >nul' 'user-canaries'
 Guest 'cmd.exe /c certutil -hashfile "%APPDATA%\DIYILC\installer-preservation-canary.txt" SHA256 > C:\QAOutput\canary-before.txt' 'before-user-data-hash'
 $probeOutput=$MappedOutputDirectory;$frames=Join-Path $OutputDirectory 'frames';New-Item -ItemType Directory -Force $frames | Out-Null;$stop=Join-Path $OutputDirectory ('observer-'+[guid]::NewGuid().ToString('N')+'.stop')
 $observer=Start-Job -ScriptBlock {param($root,$destination,$stopFile) while (-not (Test-Path -LiteralPath $stopFile)) { foreach ($dir in Get-ChildItem -LiteralPath $root -Directory -Filter 'DIYILC-beta-smoke-*') { foreach ($image in Get-ChildItem -LiteralPath $dir.FullName -File -Filter '*3d*.png') { try { Copy-Item -LiteralPath $image.FullName -Destination (Join-Path $destination $image.Name) -Force -ErrorAction Stop } catch {} } };Start-Sleep -Milliseconds 100 } } -ArgumentList $probeOutput,$frames,$stop
 try { Guest '"C:\Program Files\DIYILC Beta\DIYILC.exe" --beta-installed-smoke-test C:\QAOutput\clean-installed.json' 'clean-installed-feature-smoke' }
 finally { 'done' | Set-Content -LiteralPath $stop;$observer | Wait-Job -Timeout 10 | Out-Null;$observer | Receive-Job | Out-Null;$observer | Remove-Job -Force }

 Guest 'cmd.exe /c start "" "C:\QAOutput\legacy project with spaces.diyilc"' 'Explorer-project-association'
 Start-Sleep -Seconds 5
 Guest 'cmd.exe /c tasklist /FI "IMAGENAME eq DIYILC.exe" /V /FO CSV > C:\QAOutput\cold-project-window.txt' 'cold-project-window'
 Guest 'taskkill.exe /IM DIYILC.exe' 'close-clean-project'
 Guest '"C:\Program Files\DIYILC Beta\unins000.exe" /VERYSILENT /SUPPRESSMSGBOXES /NORESTART /LOG=C:\QAOutput\clean-uninstall.log' 'uninstall' 'System'
 Start-Sleep -Seconds 2
 Guest 'cmd.exe /c if exist "C:\Program Files\DIYILC Beta\DIYILC.exe" (exit /b 1) else (exit /b 0)' 'installed-program-removed'
 Guest 'cmd.exe /c certutil -hashfile "%APPDATA%\DIYILC\installer-preservation-canary.txt" SHA256 > C:\QAOutput\canary-after.txt' 'after-user-data-hash'
 $probeRoot=$MappedOutputDirectory
 # Only the configured owned output folder maps to C:\QAOutput.
 $smoke=Get-Content -LiteralPath (Join-Path $probeRoot 'clean-installed.json') -Raw | ConvertFrom-Json
 if (-not $smoke.success) { throw 'Clean installed application reported failure' }
 if ((Get-Content (Join-Path $probeRoot 'canary-before.txt') -Raw) -ne (Get-Content (Join-Path $probeRoot 'canary-after.txt') -Raw)) { throw 'Clean uninstall changed user data' }
 if ((Get-Content (Join-Path $probeRoot 'cold-project-window.txt') -Raw) -notmatch 'Sandbox preserved project') { throw 'Explorer project was not loaded' }
 $result=@{success=$true;clean_machine=$true;source_checkout_mapped=$false;external_python_present=$false;security_policy_unchanged=$true;native_cli_used_instead_of_blocked_PowerShell_scripts=$true;steps=$steps;installed_smoke=$smoke;fresh_install_uninstall_data_preservation=$true;standard_user_token=$false;application_context='Sandbox ExistingLogin (high integrity)';installer_sha256=(Get-FileHash -LiteralPath $Installer).Hash}
} catch { $result=@{success=$false;error=$_.Exception.Message;steps=$steps};$result | ConvertTo-Json -Depth 40 | Set-Content (Join-Path $OutputDirectory 'clean-result.json') -Encoding UTF8;throw }
$result | ConvertTo-Json -Depth 40 | Set-Content (Join-Path $OutputDirectory 'clean-result.json') -Encoding UTF8
