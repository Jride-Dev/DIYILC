"""Read-only release audit. Run from the repository root with GitHub CLI."""
import argparse
import json
from pathlib import Path
import re
import subprocess

REPO = "Jride-Dev/DIYILC"
ROOT = Path(__file__).resolve().parents[1]


def require(condition, message):
    if not condition:
        raise ValueError(message)


def api(endpoint, pages=False):
    args = ["gh", "api", "repos/" + REPO + "/" + endpoint]
    if pages:
        args += ["--paginate", "--slurp"]
    data = json.loads(subprocess.check_output(args))
    return [row for page in data for row in page] if pages else data


def in_main(sha):
    return api(f"compare/{sha}...main?per_page=1")["status"] in ("ahead", "identical")


def check_phases():
    missing = []
    pulls = api("pulls?state=closed&per_page=100", pages=True)
    for pr in pulls:
        if not pr["merged_at"] or pr["base"]["ref"] == "main":
            continue
        if not re.search(r"phase[ _-]*\d", pr["head"]["ref"] + " " + pr["title"], re.I):
            continue
        sha = pr["merge_commit_sha"]
        if not sha or not in_main(sha):
            missing.append(f"#{pr['number']} merged to {pr['base']['ref']} at {sha}")
    require(not missing, "Phase history absent from main. Inspect stacked PRs: " + ", ".join(missing))


def check_run(run, sha):
    require(run["path"] == ".github/workflows/windows-release.yml" and
            run["head_repository"]["full_name"] == REPO and run["head_branch"] == "main"
            and run["head_sha"] == sha and run["event"] in ("push", "workflow_dispatch")
            and run["conclusion"] == "success", "No successful main Windows validation at tagged source")


def check_docs(root, meta):
    for doc in ["INSTALL.md", *["docs/beta/" + name + ".md" for name in
                                ("INSTALLATION", "PORTABLE_INSTALLATION", "UPDATING", "TROUBLESHOOTING")]]:
        require((root / doc).is_file() and (root / doc).stat().st_size > 100, "Missing guide " + doc)
    readme = (root / "README.md").read_text(encoding="utf-8")
    box = readme.partition("<!-- beta-downloads -->")[2].partition("<!-- /beta-downloads -->")[0]
    require("INSTALL.md" in box and meta["version"] in box and meta["checksumUrl"] in box,
            "README is missing release or installation links")
    for kind in ("installer", "portable"):
        require(meta[kind]["url"] in box, "README mismatch for " + kind)
    require(set(re.findall(r"\d+\.\d+\.\d+-beta\.\d+", box)) == {meta["version"]},
            "Mixed versions in README download block")


def check_release():
    meta = json.loads((ROOT / "website/data/release.json").read_text(encoding="utf-8"))
    check_docs(ROOT, meta)
    public = [r for r in api("releases?per_page=100", pages=True)
              if not r["draft"] and re.fullmatch(r"v\d+\.\d+\.\d+-beta\.\d+", r["tag_name"])]
    latest = max(public, key=lambda r: tuple(map(int, re.findall(r"\d+", r["tag_name"]))))
    require(latest["tag_name"] == meta["tag"] == "v" + meta["version"], "Stale published version")
    sha = api("commits/" + meta["tag"])["sha"]
    require(sha == meta["sourceCommit"] and in_main(sha), "Release tag outside validated main history")
    import base64
    source = api("contents/src/diyilc/__init__.py?ref=" + sha)
    version = re.search(r'^VERSION = "([^"]+)"', base64.b64decode(source["content"]).decode(), re.M)[1]
    require(version == meta["version"], "Version in tagged application differs from published version")
    run = api("actions/runs/" + str(int(meta["validationRun"])))
    check_run(run, sha)
    require(run["html_url"] in latest["body"] and sha in latest["body"], "Release provenance missing")
    subprocess.run(["node", "scripts/check-release.mjs"], cwd=ROOT / "website", check=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--phases-only", action="store_true")
    args = parser.parse_args()
    check_phases()
    if not args.phases_only:
        check_release()
    print("Release synchronization checks passed")
