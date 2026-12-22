param(
    [Parameter(Mandatory=$true)][string]$Installer,
    [Parameter(Mandatory=$true)][string]$ExpectedVersion,
    [Parameter(Mandatory=$true)][string]$OutputDirectory,
    [string]$PreviousInstaller,
    [string]$Beta4Installer,
    [switch]$BootstrapOnly
)
$ErrorActionPreference='Stop'
$identity=[Security.Principal.WindowsIdentity]::GetCurrent()
if (-not ([Security.Principal.WindowsPrincipal]$identity).IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)) { throw 'Installer acceptance requires an administrator PowerShell; normal application use does not.' }
$Installer=(Resolve-Path -LiteralPath $Installer).Path
$qaRoot=[IO.Path]::GetFullPath($OutputDirectory)
New-Item -ItemType Directory -Force -Path $qaRoot | Out-Null
$registry='HKLM:\Software\Microsoft\Windows\CurrentVersion\Uninstall\{584E2E42-532A-4508-924E-DF5700A695C8}_is1'
if (Test-Path -LiteralPath $registry) { throw 'An existing beta installation is present. Use a disposable test environment; it was left untouched.' }
$installRoot=Join-Path $env:ProgramFiles 'DIYILC Beta'
if (Test-Path -LiteralPath $installRoot) { throw 'The intended installation folder already exists and was left untouched.' }
$env:APPDATA=Join-Path $qaRoot 'profile\roaming'
$env:LOCALAPPDATA=Join-Path $qaRoot 'profile\local'
$env:PYTHONPATH='';$env:PYTHONHOME='';$env:PATH="$env:SystemRoot\System32;$env:SystemRoot"
foreach ($variable in @('QT_PLUGIN_PATH','QT_QPA_PLATFORM_PLUGIN_PATH','QML2_IMPORT_PATH','QML_IMPORT_PATH','QT_QPA_PLATFORM')) { Remove-Item -LiteralPath ('Env:\'+$variable) -ErrorAction SilentlyContinue }
Set-Location -LiteralPath $qaRoot
$canaryPaths=@('projects\preserved project.diyilc','profile\roaming\DIYILC\preferences.json','profile\roaming\DIYILC\components\custom.json','profile\local\DIYILC\models\custom.bin','profile\local\DIYILC\logs\preserved.log')
foreach ($relative in $canaryPaths) {
    $path=Join-Path $qaRoot $relative
    if (Test-Path -LiteralPath $path) { throw "Test canary already exists; choose a new output directory: $path" }
    New-Item -ItemType Directory -Force -Path (Split-Path $path -Parent) | Out-Null
    if ($relative -like '*.diyilc') { [IO.File]::WriteAllText($path,'{"name":"Preserved legacy QA project","application_version":"0.8.5.3-alpha.1"}',[Text.UTF8Encoding]::new($false)) }
    elseif ($relative -like '*preferences.json') { [IO.File]::WriteAllText($path,'{"welcome_dismissed":true,"preservation_canary":"phase86"}',[Text.UTF8Encoding]::new($false)) }
    else { 'DIYILC installer preservation canary' | Set-Content -LiteralPath $path -Encoding UTF8 }
}
$hashes=@{};foreach ($relative in $canaryPaths) { $hashes[$relative]=(Get-FileHash -LiteralPath (Join-Path $qaRoot $relative)).Hash }
$results=[Collections.Generic.List[object]]::new()
function Assert-Preserved {
    foreach ($relative in $canaryPaths) { if ((Get-FileHash -LiteralPath (Join-Path $qaRoot $relative)).Hash -ne $hashes[$relative]) { throw "User-data preservation failed: $relative" } }
}
function Confirm-ApplicationPreferences {
    # Opening and saving projects legitimately updates Recent Projects. Check
    # user settings after app activity, then pin the whole file across setup.
    $relative='profile\roaming\DIYILC\preferences.json'
    $path=Join-Path $qaRoot $relative
    $settings=Get-Content -LiteralPath $path -Raw | ConvertFrom-Json
    if ($settings.preservation_canary -cne 'phase86' -or $settings.welcome_dismissed -ne $true) {
        throw 'Application lost existing preferences'
    }
    $hashes[$relative]=(Get-FileHash -LiteralPath $path).Hash
    Assert-Preserved
}
function Run-Setup([string]$file,[string]$label,[bool]$expectFailure=$false) {
    Assert-Preserved
    $log=Join-Path $qaRoot ($label+'-setup.log')
    $arguments=@('/VERYSILENT','/SUPPRESSMSGBOXES','/NORESTART','/TASKS=desktopicon',('/DIR="'+$installRoot+'"'),('/LOG="'+$log+'"'))
    $process=Start-Process -FilePath $file -ArgumentList $arguments -WindowStyle Hidden -PassThru
    if (-not $process.WaitForExit(180000)) { throw 'Setup timed out; test installation retained for inspection' }
    if ($expectFailure) { if ($process.ExitCode -eq 0) { throw 'Downgrade was unexpectedly accepted' } }
    elseif ($process.ExitCode -ne 0) { throw "Setup failed ($label): $($process.ExitCode)" }
    Assert-Preserved
    $results.Add(@{scenario=$label;exit_code=$process.ExitCode})
}
function Assert-Installed {
    $record=Get-ItemProperty -LiteralPath $registry
    if ($record.DisplayVersion -ne $ExpectedVersion) { throw 'Installed Apps version mismatch' }
    if (-not (Test-Path -LiteralPath (Join-Path $installRoot 'DIYILC.exe'))) { throw 'Installed executable missing' }
    if (-not $BootstrapOnly -and (Get-Item -LiteralPath (Join-Path $installRoot 'DIYILC.exe')).VersionInfo.ProductVersion -ne $ExpectedVersion) { throw 'Windows executable product version mismatch' }
    $command=(Get-ItemProperty -LiteralPath 'HKLM:\Software\Classes\DIYILC.Beta.Project\shell\open\command').'(default)'
    if ($command -ne ('"'+$installRoot+'\DIYILC.exe" "%1"')) { throw 'Project association is not correctly quoted' }
    foreach ($shortcut in @((Join-Path $env:ProgramData 'Microsoft\Windows\Start Menu\Programs\DIYILC Beta\DIYILC.lnk'),(Join-Path $env:PUBLIC 'Desktop\DIYILC Beta.lnk'))) { if (-not (Test-Path -LiteralPath $shortcut)) { throw "Shortcut missing: $shortcut" } }
    Assert-Preserved
}
function Launch-And-Close([string]$file,[string]$label,[string]$expectedTitle='DIYILC') {
    $process=Start-Process -FilePath $file -PassThru
    if (-not $process) { throw "Shell launch returned no process: $label" }
    $deadline=[DateTime]::UtcNow.AddSeconds(40)
    do { Start-Sleep -Milliseconds 250;$process.Refresh() } while (-not $process.HasExited -and $process.MainWindowTitle -notlike ('*'+$expectedTitle+'*') -and [DateTime]::UtcNow -lt $deadline)
    if ($process.HasExited -or $process.MainWindowTitle -notlike ('*'+$expectedTitle+'*')) { throw "Application window did not open: $label" }
    $process.CloseMainWindow() | Out-Null
    if (-not $process.WaitForExit(20000)) { throw 'Close the test application manually; no forced closure was performed' }
    Confirm-ApplicationPreferences
    $results.Add(@{scenario=$label;passed=$true})
}
function Run-Installed-Smoke([string]$label) {
    if ($BootstrapOnly) { Launch-And-Close (Join-Path $installRoot 'DIYILC.exe') $label;return }
    $output=Join-Path $qaRoot ($label+'-installed.json')
    $process=Start-Process -FilePath (Join-Path $installRoot 'DIYILC.exe') -ArgumentList @('--phase9-smoke-test',('"'+$output+'"')) -WindowStyle Hidden -PassThru
    if (-not $process.WaitForExit(240000)) { throw 'Installed feature smoke timed out; application retained for inspection' }
    if ($process.ExitCode -ne 0) { throw "Installed feature smoke failed: $output" }
    $smoke=Get-Content -LiteralPath $output -Raw | ConvertFrom-Json
    if (-not $smoke.success -or $smoke.build.application_version -ne $ExpectedVersion) { throw 'Installed smoke/version failure' }
    if ($smoke.assembly.steps -ne 10 -or $smoke.output_networks.inspection_steps -ne 7 -or -not $smoke.output_networks.project_unchanged) { throw 'Installed Phase 9 acceptance incomplete' }
    Confirm-ApplicationPreferences
    Launch-And-Close $smoke.project_with_spaces ($label+'-Explorer-association') 'DIYILC Installer QA'
    $results.Add(@{scenario=$label;installed_smoke=$smoke})
}
function Uninstall([string]$label) {
    # Inno may allocate unins001.exe (or later) after an upgrade. Exercise the
    # actual registered uninstaller, exactly as Installed Apps does.
    $command=(Get-ItemProperty -LiteralPath $registry).UninstallString
    if ($command -notmatch '^"([^"]+)"(?:\s.*)?$') { throw 'Unexpected registered uninstaller command' }
    $uninstaller=[IO.Path]::GetFullPath($Matches[1])
    if ((Split-Path $uninstaller -Parent) -ne $installRoot -or (Split-Path $uninstaller -Leaf) -notmatch '^unins\d+\.exe$') { throw 'Registered uninstaller is outside the test installation' }
    $process=Start-Process -FilePath $uninstaller -ArgumentList @('/VERYSILENT','/SUPPRESSMSGBOXES','/NORESTART',('/LOG="'+(Join-Path $qaRoot ($label+'-uninstall.log'))+'"')) -WindowStyle Hidden -PassThru
    if (-not $process.WaitForExit(120000) -or $process.ExitCode -ne 0) { throw 'Uninstall did not complete' }
    Start-Sleep -Seconds 2
    if (Test-Path -LiteralPath $registry) { throw 'Installed Apps entry survived uninstall' }
    if (Test-Path -LiteralPath (Join-Path $installRoot 'DIYILC.exe')) { throw 'Installed program survived uninstall' }
    if (Test-Path -LiteralPath (Join-Path $installRoot '_internal')) { throw 'Bundled runtime survived uninstall' }
    foreach ($shortcut in @((Join-Path $env:ProgramData 'Microsoft\Windows\Start Menu\Programs\DIYILC Beta\DIYILC.lnk'),(Join-Path $env:PUBLIC 'Desktop\DIYILC Beta.lnk'))) { if (Test-Path -LiteralPath $shortcut) { throw 'Application shortcut survived uninstall' } }
    if (Test-Path -LiteralPath 'HKLM:\Software\Classes\DIYILC.Beta.Project') { throw 'Application association survived uninstall' }
    Assert-Preserved;$results.Add(@{scenario=$label;user_data_preserved=$true})
}
try {
    Run-Setup $Installer 'fresh';Assert-Installed
    $expectedOrder=(Get-ItemProperty -LiteralPath 'HKLM:\Software\DIYILC\Beta').ReleaseOrder
    Launch-And-Close (Join-Path $env:ProgramData 'Microsoft\Windows\Start Menu\Programs\DIYILC Beta\DIYILC.lnk') 'Start Menu'
    Launch-And-Close (Join-Path $env:PUBLIC 'Desktop\DIYILC Beta.lnk') 'Desktop'
    Launch-And-Close (Join-Path $qaRoot 'projects\preserved project.diyilc') 'Existing project from another folder' 'Preserved legacy QA project'
    Run-Installed-Smoke 'fresh';Uninstall 'first'
    Run-Setup $Installer 'reinstall';Assert-Installed
    Run-Setup $Installer 'repair-in-place';Assert-Installed
    Run-Installed-Smoke 'reinstalled';Uninstall 'second'
    if ($PreviousInstaller) {
        Run-Setup $PreviousInstaller 'previous-version'
        if (-not (Test-Path -LiteralPath $registry) -or (Get-ItemProperty -LiteralPath 'HKLM:\Software\DIYILC\Beta').ReleaseOrder -ge $expectedOrder) { throw 'Previous installer did not create an actual older compatible beta-channel installation' }
        Run-Setup $Installer 'upgrade';Assert-Installed
        Run-Setup $PreviousInstaller 'downgrade-blocked' $true;Assert-Installed;Run-Installed-Smoke 'upgraded';Uninstall 'upgrade-final'
    } else {
        Run-Setup $Installer 'upgrade-seed';Run-Setup $Installer 'same-version-repair';Assert-Installed;Uninstall 'repair-final'
    }
    if ($Beta4Installer) {
        Run-Setup $Beta4Installer 'beta4-seed'
        if ((Get-Item -LiteralPath (Join-Path $installRoot 'DIYILC.exe')).VersionInfo.ProductVersion -ne '0.9.0-beta.4') { throw 'Incorrect beta.4 seed' }
        Run-Setup $Installer 'beta4-upgrade';Assert-Installed
        Run-Setup $Beta4Installer 'beta4-downgrade-blocked' $true
        Assert-Installed;Run-Installed-Smoke 'from-beta4';Uninstall 'beta4-final'
    }
    $report=@{success=$true;expected_version=$ExpectedVersion;bootstrap_only=[bool]$BootstrapOnly;installer=(Get-FileHash -LiteralPath $Installer).Hash;installation_path=$installRoot;tests=$results;preserved_paths=$canaryPaths;clean_machine=$false;developer_environment_removed=$true;os=[Environment]::OSVersion.VersionString;account_context='elevated local administrator harness';application_token_note='Host harness is elevated; independent standard-user acceptance must be recorded separately'}
} catch { $report=@{success=$false;error=$_.Exception.Message;tests=$results};$report | ConvertTo-Json -Depth 40 | Set-Content -LiteralPath (Join-Path $qaRoot 'installer-test.json') -Encoding UTF8;throw }
$report | ConvertTo-Json -Depth 40 | Set-Content -LiteralPath (Join-Path $qaRoot 'installer-test.json') -Encoding UTF8
