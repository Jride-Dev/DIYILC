# Historical entry point; permanent storage policy delegates to the single active build.
& (Join-Path $PSScriptRoot 'build_windows.ps1') @args
