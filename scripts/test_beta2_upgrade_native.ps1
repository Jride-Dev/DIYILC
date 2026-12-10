param([string]$Installer,[string]$PreviousInstaller,[string]$ManagedCanarySetup,[string]$OutputDirectory)
$ErrorActionPreference='Stop'
$existing=(& wsb.exe list --raw | Out-String | ConvertFrom-Json).WindowsSandboxEnvironments
if (@($existing).Count) {throw 'Existing Sandbox environments left untouched'}
$qaRoot=[IO.Path]::GetFullPath($OutputDirectory)
if (-not $qaRoot.StartsWith('F:\DIYILC\build\',[StringComparison]::OrdinalIgnoreCase) -or (Test-Path -LiteralPath $qaRoot)){throw 'Use a fresh build-owned QA folder'}
$inputRoot=Join-Path $qaRoot 'input';$outputRoot=Join-Path $qaRoot 'output'
New-Item -ItemType Directory -Path $inputRoot,$outputRoot|Out-Null
Copy-Item -LiteralPath $Installer -Destination (Join-Path $inputRoot 'Setup.exe')
Copy-Item -LiteralPath $PreviousInstaller -Destination (Join-Path $inputRoot 'Previous.exe')
Copy-Item -LiteralPath $ManagedCanarySetup -Destination (Join-Path $inputRoot 'ManagedCanary.exe')
[IO.File]::WriteAllText((Join-Path $inputRoot 'legacy.diyilc'),'{"name":"Upgrade preserved project","application_version":"0.8.5.3-alpha.1"}',[Text.UTF8Encoding]::new($false))
[IO.File]::WriteAllText((Join-Path $inputRoot 'canary.txt'),'Installer QA user-owned data must survive.')
[IO.File]::WriteAllText((Join-Path $inputRoot 'preferences.json'),'{"welcome_dismissed":true,"upgrade_canary":"preserved","custom_library":"C:\\UserLibrary"}')
$config='<Configuration><Networking>Disable</Networking><ClipboardRedirection>Disable</ClipboardRedirection><AudioInput>Disable</AudioInput><VideoInput>Disable</VideoInput><PrinterRedirection>Disable</PrinterRedirection><MemoryInMB>8192</MemoryInMB><MappedFolders><MappedFolder><HostFolder>'+$inputRoot+'</HostFolder><SandboxFolder>C:\QAInput</SandboxFolder><ReadOnly>true</ReadOnly></MappedFolder><MappedFolder><HostFolder>'+$outputRoot+'</HostFolder><SandboxFolder>C:\QAOutput</SandboxFolder><ReadOnly>false</ReadOnly></MappedFolder></MappedFolders></Configuration>'
$created=& wsb.exe start --config $config --raw | Out-String | ConvertFrom-Json
$sandboxId=$created.Id
if (-not $sandboxId){$entries=(& wsb.exe list --raw|Out-String|ConvertFrom-Json).WindowsSandboxEnvironments;if(@($entries).Count -ne 1){throw 'Cannot identify owned Sandbox'};$sandboxId=@($entries)[0].Id}
$steps=[Collections.Generic.List[object]]::new()
function Guest([string]$command,[string]$scenario,[string]$context='ExistingLogin',[int]$expected=0){
 $info=[Diagnostics.ProcessStartInfo]::new();$info.FileName=(Get-Command wsb.exe).Source
 $info.UseShellExecute=$false;$info.CreateNoWindow=$true;$info.RedirectStandardOutput=$true;$info.RedirectStandardError=$true
 foreach($argument in @('exec','--id',$sandboxId,'-r',$context,'--raw','-c',$command)){$info.ArgumentList.Add($argument)}
 $process=[Diagnostics.Process]::Start($info);$stdout=$process.StandardOutput.ReadToEndAsync();$stderr=$process.StandardError.ReadToEndAsync();$deadline=[DateTime]::UtcNow.AddMinutes(5)
 while(-not $process.WaitForExit(1000)){if([DateTime]::UtcNow -gt $deadline){$process.Kill();throw ('Sandbox command timed out: '+$scenario)}}
 $raw=$stdout.GetAwaiter().GetResult()
 if(-not $raw){throw ('Sandbox CLI returned no result for '+$scenario+': '+$stderr.GetAwaiter().GetResult())}
 $result=$raw|ConvertFrom-Json
 if(-not $result.PSObject.Properties['ExitCode']){throw ('Missing guest exit status: '+$scenario)}
 $steps.Add(@{scenario=$scenario;context=$context;exit_code=$result.ExitCode})
 if([long]$result.ExitCode -ne $expected){throw ($scenario+' returned '+$result.ExitCode+' expected '+$expected)}
 Write-Output ('Passed: '+$scenario)
}
function Setup([string]$file,[string]$scenario,[int]$expected=0){Guest ('"C:\QAInput\'+$file+'" /VERYSILENT /SUPPRESSMSGBOXES /NORESTART /TASKS=desktopicon /LOG=C:\QAOutput\'+$scenario+'-setup.log') $scenario 'System' $expected}
function Uninstall([string]$scenario){
 Guest ('cmd.exe /c reg query "HKLM\Software\Microsoft\Windows\CurrentVersion\Uninstall\{584E2E42-532A-4508-924E-DF5700A695C8}_is1" /v UninstallString > C:\QAOutput\'+$scenario+'-uninstaller.txt') ($scenario+'-registered-uninstaller') 'System'
 $line=Get-Content (Join-Path $outputRoot ($scenario+'-uninstaller.txt')) -Raw
 $match=[regex]::Match($line,'REG_SZ\s+"?([^"\r\n]+?unins\d{3}\.exe)"?')
 if(-not $match.Success){throw 'Cannot resolve registered QA uninstaller'}
 $file=$match.Groups[1].Value
 if([IO.Path]::GetFullPath($file) -notmatch '^C:\\Program Files\\DIYILC Beta\\unins\d{3}\.exe$'){throw 'Unexpected QA uninstall target'}
 Guest ('"'+$file+'" /VERYSILENT /SUPPRESSMSGBOXES /NORESTART /LOG=C:\QAOutput\'+$scenario+'-uninstall.log') $scenario 'System'
 Guest 'cmd.exe /c if exist "C:\Program Files\DIYILC Beta\DIYILC.exe" (exit /b 1) else (exit /b 0)' ($scenario+'-program-removed')
 Guest 'cmd.exe /c if exist "C:\Program Files\DIYILC Beta\_internal" (exit /b 1) else (exit /b 0)' ($scenario+'-runtime-removed')
}
function Smoke([string]$scenario){
 Guest ('"C:\Program Files\DIYILC Beta\DIYILC.exe" --phase88a-smoke-test C:\QAOutput\'+$scenario+'-installed.json') ($scenario+'-installed-smoke')
 $s=Get-Content -LiteralPath (Join-Path $outputRoot ($scenario+'-installed.json')) -Raw|ConvertFrom-Json
 if(-not $s.success -or $s.build.application_version -ne '0.9.0-beta.2' -or $s.accepted_assets_hash_verified -ne 46){throw 'Installed feature/version/assets failure'}
 Guest ('cmd.exe /c reg query "HKLM\Software\Microsoft\Windows\CurrentVersion\Uninstall\{584E2E42-532A-4508-924E-DF5700A695C8}_is1" /v DisplayVersion > C:\QAOutput\'+$scenario+'-version.txt') ($scenario+'-version')
 if((Get-Content (Join-Path $outputRoot ($scenario+'-version.txt')) -Raw) -notmatch '0\.9\.0-beta\.2'){throw 'Installed Apps version mismatch'}
}
try{
 Start-Process -FilePath (Get-Command wsb.exe).Source -ArgumentList @('connect','--id',$sandboxId) -WindowStyle Hidden | Out-Null
 Start-Sleep -Seconds 5
 Guest 'cmd.exe /c ver > C:\QAOutput\os.txt' 'guest-os'
 Guest 'cmd.exe /c if exist F:\DIYILC (exit /b 1) else (exit /b 0)' 'source-checkout-absent'
 Guest 'cmd.exe /c where python.exe > C:\QAOutput\python-path.txt 2>&1' 'external-python-absent' 'ExistingLogin' 1
 Guest 'cmd.exe /c mkdir "%APPDATA%\DIYILC" 2>nul & copy /y C:\QAInput\canary.txt "%APPDATA%\DIYILC\upgrade-user-canary.txt" >nul & copy /y C:\QAInput\legacy.diyilc "C:\QAOutput\preserved project.diyilc" >nul' 'user-canaries'
 Guest 'cmd.exe /c copy /y C:\QAInput\preferences.json "%APPDATA%\DIYILC\preferences.json" >nul' 'user-settings-seed'
 Guest 'cmd.exe /c certutil -hashfile "%APPDATA%\DIYILC\upgrade-user-canary.txt" SHA256 > C:\QAOutput\user-before.txt' 'user-hash-before'
 Setup 'Setup.exe' 'fresh';Smoke 'fresh';Uninstall 'fresh-uninstall'
 Setup 'Setup.exe' 'reinstall';Setup 'Setup.exe' 'same-version-repair';Setup 'Setup.exe' 'second-same-version-repair';Smoke 'reinstalled';Uninstall 'reinstall-uninstall'
 Setup 'Previous.exe' 'previous-version'
 Setup 'ManagedCanary.exe' 'old-managed-file-instrumentation'
 Guest 'cmd.exe /c if exist "C:\Program Files\DIYILC Beta\obsolete-managed-canary.txt" (exit /b 0) else (exit /b 1)' 'obsolete-managed-file-present'
 Guest 'cmd.exe /c copy /y C:\QAInput\canary.txt "C:\Program Files\DIYILC Beta\user-unmanaged-canary.txt" >nul' 'unmanaged-user-file-seed' 'System'
 Setup 'Setup.exe' 'upgrade'
 Guest 'cmd.exe /c if exist "C:\Program Files\DIYILC Beta\obsolete-managed-canary.txt" (exit /b 1) else (exit /b 0)' 'obsolete-managed-file-removed'
 Guest 'cmd.exe /c if exist "C:\Program Files\DIYILC Beta\user-unmanaged-canary.txt" (exit /b 0) else (exit /b 1)' 'unmanaged-user-file-preserved'
 Setup 'Previous.exe' 'downgrade-blocked' 1
 if((Get-Content (Join-Path $outputRoot 'downgrade-blocked-setup.log') -Raw) -notmatch 'A newer DIYILC Beta is installed'){throw 'Downgrade was not rejected for the expected version reason'}
 Smoke 'upgraded'
 Guest 'cmd.exe /c start "" "C:\QAOutput\preserved project.diyilc"' 'project-association'
 Start-Sleep -Seconds 5
 Guest 'cmd.exe /c tasklist /FI "IMAGENAME eq DIYILC.exe" /V /FO CSV > C:\QAOutput\project-window.txt' 'project-window'
 if((Get-Content (Join-Path $outputRoot 'project-window.txt') -Raw) -notmatch 'Upgrade preserved project'){throw 'Associated project did not open'}
 Guest 'taskkill.exe /IM DIYILC.exe' 'close-qa-project'
 Uninstall 'upgrade-uninstall'
 Guest 'cmd.exe /c certutil -hashfile "%APPDATA%\DIYILC\upgrade-user-canary.txt" SHA256 > C:\QAOutput\user-after.txt' 'user-hash-after'
 if((Get-Content (Join-Path $outputRoot 'user-before.txt') -Raw) -ne (Get-Content (Join-Path $outputRoot 'user-after.txt') -Raw)){throw 'User AppData changed'}
 if((Get-FileHash (Join-Path $outputRoot 'preserved project.diyilc')).Hash -ne (Get-FileHash (Join-Path $inputRoot 'legacy.diyilc')).Hash){throw 'User project changed'}
 Guest 'cmd.exe /c copy /y "%APPDATA%\DIYILC\preferences.json" C:\QAOutput\preferences-after.json >nul' 'user-settings-after'
 $settings=Get-Content (Join-Path $outputRoot 'preferences-after.json') -Raw|ConvertFrom-Json
 if($settings.upgrade_canary -ne 'preserved' -or $settings.custom_library -ne 'C:\UserLibrary'){throw 'User settings changed'}
 $report=@{success=$true;bootstrap_only=$false;expected_version='0.9.0-beta.2';installer=(Get-FileHash -LiteralPath $Installer).Hash;tests=$steps;clean_machine=$true;source_checkout_mapped=$false;obsolete_managed_file_removed=$true;unmanaged_user_file_preserved=$true;user_data_preserved=$true;application_context='Sandbox ExistingLogin; not an independent standard-user token test';host_existing_installation_touched=$false;os=(Get-Content (Join-Path $outputRoot 'os.txt') -Raw).Trim()}
}catch{$report=@{success=$false;error=$_.Exception.Message;tests=$steps};throw}
finally{
 $report|ConvertTo-Json -Depth 30|Set-Content -LiteralPath (Join-Path $qaRoot 'installer-test.json') -Encoding UTF8
 & wsb.exe stop --id $sandboxId
}
