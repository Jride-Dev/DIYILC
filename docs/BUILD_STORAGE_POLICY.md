# Permanent build and storage policy

Effective from Phase 8; supersedes all older phase-specific output paths.

Source: F:\DIYILC. Active onedir distribution: F:\DIYILC\dist\DIYILC. Build with scripts/build_windows.ps1. Blender and FreeCAD remain development tools, not bundled runtime dependencies.

The build runs tests, stages a candidate under build, smoke-tests it and checks required assets. It then requests graceful closure of the active executable, retains a temporary rollback copy, promotes the candidate and smoke-tests the active executable. Activation failure restores the previous distribution. Success removes temporary staging, work, test and rollback folders. Required Qt/VTK dependencies and the established ICU packaging fix remain.

Historical build wrappers delegate to this script. Milestones belong in Git commits/tags and release reports rather than duplicated Python/Qt/VTK runtimes. Release records identify version, source commit, UTC build date, Python/dependency versions, regression/smoke results and executable hash.

Cleanup requires an inventory identifying path, bytes, purpose, source control, regenerability and continued need. Never delete original modeling files, source, tests, docs, research, definitions, user projects or Git data. Retain directories with uncertain purpose. Manufacturer downloads under build/phase6-research remain preserved. Initial inventory and actual removals are recorded separately.
