#Requires -Version 5.1
<# Publish maintained navigation pages to the native Wiki after initialization. #>
[CmdletBinding(SupportsShouldProcess=$true)]
param([Parameter(Mandatory=$true)][string]$SourceRef)
$ErrorActionPreference='Stop'
$wikiRoot=Split-Path $PSScriptRoot -Parent
$wikiSource=Join-Path $wikiRoot 'docs\wiki-source'
if ($SourceRef -notmatch '^[0-9a-f]{40}$') { throw 'Supply the exact published 40-character source commit.' }
$wikiUrl='https://github.com/Jride-Dev/DIYILC.wiki.git'
$refs=git ls-remote $wikiUrl
if ($LASTEXITCODE -ne 0 -or -not $refs) { throw 'Native Wiki unavailable. Create and save its Home page on GitHub once, then retry.' }
if (-not $PSCmdlet.ShouldProcess($wikiUrl,'Publish versioned Wiki pages without deleting existing pages')) { return }
$wikiStage=Join-Path $wikiRoot ('build\wiki-publish-'+[guid]::NewGuid().ToString('N'))
git clone $wikiUrl $wikiStage
if ($LASTEXITCODE -ne 0) { throw 'Wiki clone failed.' }
foreach ($page in Get-ChildItem -LiteralPath $wikiSource -Filter '*.md') {
 $text=[IO.File]::ReadAllText($page.FullName).Replace('/blob/main/','/blob/'+$SourceRef+'/')
 [IO.File]::WriteAllText((Join-Path $wikiStage $page.Name),$text,[Text.UTF8Encoding]::new($false))
}
git -C $wikiStage add -- '*.md'
git -C $wikiStage diff --cached --quiet
if ($LASTEXITCODE -eq 0) { Write-Host 'Wiki already matches maintained sources.'; return }
git -C $wikiStage commit -m "Publish DIYILC maintained Wiki navigation for $SourceRef"
if ($LASTEXITCODE -ne 0) { throw 'Wiki commit failed.' }
git -C $wikiStage -c credential.helper= -c 'credential.helper=!gh auth git-credential' push origin HEAD
if ($LASTEXITCODE -ne 0) { throw 'Wiki push failed; temporary staging retained for inspection.' }
Write-Host 'Native Wiki published. Staging retained under build for audited cleanup.'
