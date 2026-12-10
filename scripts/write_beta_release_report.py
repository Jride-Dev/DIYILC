"""Render measured installer acceptance metadata; never infers clean-machine success."""
import json,hashlib
from pathlib import Path
root=Path(__file__).resolve().parents[1]
release=json.loads((root/'release/release.json').read_text(encoding='utf-8-sig'))
artifact=root/'release'/release['installer_file']
assert artifact.stat().st_size==release['installer_bytes']
with artifact.open('rb') as stream:assert hashlib.file_digest(stream,'sha256').hexdigest().upper()==release['sha256']
host=release['installer_acceptance'];assert host['success'] and not host['bootstrap_only']
tests=release['regression_tests'];steps=host['tests']
if release['application_version'] != '0.9.0-beta.1':
    # Preserve the original beta.1/Phase 8.6 report as historical evidence.
    target=root/'docs/releases'/f"{release['application_version']}-installer-validation.md"
    rows='\n'.join(f"| {s['scenario']} | {s.get('exit_code', 'passed')} | {s.get('context', 'recorded acceptance')} |" for s in steps)
    target.write_text(f'''# {release['application_version']} Windows installer validation

Installer: **{release['installer_file']}**, **{release['installer_bytes']:,} bytes**.

SHA256: `{release['sha256']}`. Compiler: {release['compiler']}. Signing: {release['signing_status']}.

Frozen packaging source: `{release['source_commit']}`. Payload executable SHA256: `{release['payload_sha256']}`.

Regression: **{tests['tests']} passed**, {tests['failures']} failures, {tests['errors']} errors, {tests['skipped']} skipped. The permanent builder passed staged and active application smoke tests before compilation.

Actual installer acceptance: **{host['success']}**. Clean disposable Windows environment: **{host.get('clean_machine',False)}**. OS: {host.get('os','See acceptance JSON')}. Application context: {host.get('application_context','See acceptance JSON')}. This does not claim independent standard-user token acceptance.

The upgrade starts with the genuine beta.1 installer. A test-only Inno fixture appends an obsolete managed marker to its uninstall log. The beta.2 upgrade must remove that managed marker while retaining a separate unmanaged file, an external project and user settings. This demonstrates managed-file cleanup rather than broad directory deletion.

| Scenario | Exit code (all matched expected results) | Context |
| --- | --- | --- |
{rows}

User data preserved: **{host.get('user_data_preserved',False)}**. Obsolete managed marker removed: **{host.get('obsolete_managed_file_removed',False)}**. Unmanaged user file preserved: **{host.get('unmanaged_user_file_preserved',False)}**. Host existing installation touched: **{host.get('host_existing_installation_touched',False)}**.

This report is separate from the original beta.1 installer validation and the original beta.2 portable build. The published beta.1 installer is retained unchanged. Both formats remain experimental with respect to real-world schematic recognition; installer success does not establish circuit correctness or construction safety.
''',encoding='utf-8')
    print(target)
    raise SystemExit(0)
clean_path=root/'docs/phase8_6_clean_machine.json';clean=json.loads(clean_path.read_text(encoding='utf-8-sig')) if clean_path.exists() else None
normal_path=root/'docs/phase8_6_standard_user.json';normal=json.loads(normal_path.read_text(encoding='utf-8-sig')) if normal_path.exists() else None
if clean and clean.get('installer_sha256','').upper()!=release['sha256'].upper():clean=None
if normal and normal.get('installed_executable_sha256','').upper()!=release['payload_sha256'].upper():normal=None
text=f'''# Phase 8.6 — Windows beta release report

Application: **{release['application_version']}**. Frozen application source: `{release['source_commit']}`. Build date (UTC): {release['built_at_utc']}.

## Installer and repeatability

- Installer: [{release['installer_file']}](../release/{release['installer_file']})
- File size: **{release['installer_bytes']:,} bytes**
- SHA256: `{release['sha256']}`
- Compiler: **{release['compiler']}**
- Signing: **{release['signing_status']}**. No trusted public certificate or SmartScreen approval is claimed.
- Channel AppId: `{release['app_id']}`; per-machine Program Files\\DIYILC Beta installation with administrator consent.
- The application uses an as-invoker manifest. The only permanent development runtime remains F:\\DIYILC\\dist\\DIYILC\\DIYILC.exe.
- Runtime payload: **{release['payload_distribution_bytes']:,} bytes**. No additional permanent unpacked release runtime.

The public version is defined by diyilc.VERSION; setuptools, Windows resources, About, diagnostics, feedback, setup and Installed Apps derive from it. Build metadata records source commit, build time, platform, Python and dependency versions. The repository contains the installer, permanent builder, beta build/promotion scripts and acceptance drivers; see [BUILD_BETA.md](BUILD_BETA.md). The release checksum and metadata are beside the installer.

## Regression and actual installation acceptance

Final build regression: **{tests['tests']} tests, {tests['failures']} failures, {tests['errors']} errors, {tests['skipped']} skipped**. All 584 baseline regressions are retained. The new support/path/version tests use actual Qt interactions where appropriate. The packaged application passed staged and active smoke tests before installer compilation.

Actual host installer test success: **{host['success']}**. OS: {host['os']}. The test installation path contains spaces. Developer Python/Qt paths were removed from the installed harness environment.

| Scenario | Result |
|---|---|
'''
for step in steps:
    value='passed' if step.get('passed') or step.get('user_data_preserved') or step.get('installed_smoke',{}).get('success') else 'exit '+str(step.get('exit_code'))
    text+=f"| {step['scenario']} | {value} |\n"
text+='''
The host tests exercised fresh install, Start Menu and optional desktop shortcuts, a legacy project in another folder/drive, actual Explorer association with spaces, save/reopen, reinstall, actual older-version upgrade, blocked downgrade and uninstall. Installed feature smoke checks all 46 accepted asset hashes, component/catalog use, independent pickup conductors and wiring, structured import, visual PDF/SVG/image review, offline RapidOCR, 2D/3D views and local diagnostics/feedback ZIP creation. Temporary source/project fixtures are removed only after their checks; no checkout is required by the installed smoke.

## Clean-machine and normal-user results

'''
text+=f"Clean Windows Sandbox acceptance: **{bool(clean and clean.get('success'))}**. "
if clean:
    text+='The fresh Windows 11 guest had no external Python or source checkout. Only owned test input/output folders were mapped; networking and input sharing were disabled. Native Sandbox CLI execution was used without changing the guest PowerShell script policy. Fresh install, installed feature smoke, actual project association and user-data-preserving uninstall passed. Rendered 3D frames were retained and inspected. The guest login token is high integrity; it is not described as a standard-user test.\n\n'
else:text+='Unavailable or not yet recorded; no clean-machine claim is made.\n\n'
text+=f"Separate normal host-user installed smoke: **{bool(normal and normal.get('success'))}**. "
if normal:text+=f"Ordinary launch without RunAs from a non-elevated user passed in {normal['installed_smoke_seconds']} seconds with developer paths cleared.\n\n"
else:text+='Not recorded; no independent standard-token claim is made.\n\n'
text+='''Windows 10 was unavailable and is not claimed. The beta installer requires Windows 11 x64. Actual host and guest build information is preserved in the JSON evidence; compatibility with every Windows/GPU configuration is not inferred.

## Data preservation, diagnostics and beta guides

Settings use APPDATA\\DIYILC, logs use LOCALAPPDATA\\DIYILC\\logs, and projects remain user-selected. Saves/exports inside Program Files or the distribution are rejected. Installer-managed binaries, shortcuts and application-specific associations are removed; external projects, models, libraries, settings and diagnostic canaries survived uninstall/reinstall/upgrade. No broad AppData/Documents deletion or destructive schema migration is implemented.

Help provides About, Open log folder, Export diagnostics and Report a problem. ZIP exports contain selected bounded logs and version/system information; local paths in stacks are warned about. Projects are never attached automatically. Optional screenshots and diagnostic archives are chosen explicitly; no upload or account is required. The first-launch welcome can be dismissed persistently. All seven requested beta guides are included.

Native diagnostics retain faulthandler support where available, not full Windows minidumps. A handled Windows RPC notification 0x8001010d was printed during a regression GUI window creation; the process continued and all tests passed. Subsequent portable, installed, clean-guest and normal-user smoke runs passed. This diagnostic noise remains a follow-up item rather than being hidden as a claimed crash fix.

## Remaining limitations

- This is an unsigned beta; trusted signing and final branding approval remain pending. The documented temporary circuit-monogram icon is shared by application, installer and shortcuts.
- General automatic raster net reconstruction remains experimental and requires review. Physical amplifier layouts are not safety certified; circuit simulation and PCB fabrication are not implemented. Some package/geometry evidence remains provisional.
- Windows 10 and broader hardware coverage remain external testing priorities.
- No new component batch was added: 46 accepted GLBs and 46 original CAD sources are preserved; new accepted geometry count 0.

No mandatory installer gate failed in the measured release acceptance. Signing/branding and broader hardware testing are explicit beta limitations, not claims of completed certification.

## Temporary-artifact cleanup

The permanent builder cleaned its own staging, work, test and rollback directories after active validation. A later attempt to remove additional compressed installer/test fixtures was rejected by automatic approval review with the reason "blocked by policy". Those artifacts remain; no deletion workaround was attempted. This storage cleanup is unfinished, separately from the successful installer acceptance. See [the audited manual cleanup list](phase8_6_manual_cleanup.txt) and [path/size inventory](phase8_6_cleanup_audit.json). Source, user projects, accepted assets and Git data are excluded.

## Evidence

- [Baseline audit](phase8_6_baseline_audit.json)
- [Installer and checksum metadata](../release/release.json)
- [Clean-machine evidence](phase8_6_clean_machine.json)
- [Normal-user installed evidence](phase8_6_standard_user.json)
- [Literal Explorer double-click evidence](phase8_6_explorer_double_click.json)
- [Final preservation and artifact audit](phase8_6_final_validation.json)
'''
(root/'docs/phase8_6_beta_release_report.md').write_text(text,encoding='utf-8')
