# Windows beta publication

A local executable is a development build. An Actions artifact is a temporary test download with a 14-day retention period. Merging code makes it part of main. Only a **published prerelease** with tested, publicly retrievable binaries delivers an update to users.

## Before promotion

1. Inspect merged PRs and their actual base branches. Run `python tools/release_sync.py --phases-only`. Merge stranded phases by integration PR with history preserved. Retarget remaining dependent PRs and rerun validation. The audit uses merged phase PRs as the completion signal. Unsubmitted or unmerged work needs manual review.
2. Merge only after validation. Wait for the **main push** Windows workflow to finish. Use its 40-character commit and run ID. Check the application version is unused, the regression count has not dropped, and the installer, extracted ZIP and asset checks passed. Keep the release notes at `docs/releases/v<VERSION>.md` with both filenames, exact tested SHA, run URL and test count.
3. Run `python tools/release_beta.py RUN_ID SOURCE_SHA` without flags on the Windows checkout. This checks artifact digest, installer metadata, installation evidence, ZIP payload, frozen version and regression results. Also inspect the prior public beta upgrade coverage when changing versions. Test the candidate on a disposable clean Windows system and record the actual account context. Never test uninstallation against a user's installed copy.

## Publishing requires explicit authorization every time

With authorization only, add `--publish v<VERSION>` to that command. It checks ancestry and the main validation run, rejects existing tags and releases, stages the original binaries and checksums as a draft, then verifies assets before publication. If interrupted, inspect the release and tag before any retry. Never overwrite published binaries or retag a version. For an existing release, use `--verify-public` to recheck public files and regenerate the README block and website manifest without publishing.

Create a separate documentation PR with those changes, release notes, illustrated installation instructions, Wiki sources and evidence. Run `python tools/release_sync.py`, release unit tests and website tests. Merge after green checks, confirm Pages deployed the correct SHA and verify live buttons, sizes and hashes anonymously. Sync the Wiki without overwriting unrelated edits. Never expose private projects, tokens, logs or personal screenshots.

The read-only **Published beta and phase ancestry** workflow checks main, PRs and the daily schedule. It flags missing stacked phase merges, stale public versions, missing documentation, download URLs, asset metadata, checksums, incorrect application versions at the tag and missing validation runs. A newer development version on main can legitimately differ from the public release. If Actions history becomes unavailable, investigate and retain the release evidence before changing this gate.

## Required status in every future development report

| Record | Include |
|---|---|
| Development | Version, source SHA and local executable verification |
| Main | Version, verified remote SHA, PR URLs, actual merge destinations and outstanding work |
| Public release | Version, tag SHA, release URL and difference from main |
| Installer | Published or pending, live URL, size, SHA-256 and tested upgrade origins |
| Portable ZIP | Published or pending, live URL, size, SHA-256 and extracted smoke result |
| Website | Deployment run and SHA, live version, link checks and Wiki status |
| Validation | Tests, assets, Windows/account contexts and limitations |

See [Windows CI](WINDOWS_CI_AND_SIGNPATH.md) and [storage policy](BUILD_STORAGE_POLICY.md).
