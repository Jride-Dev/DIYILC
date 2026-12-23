"""Promote the exact Windows Actions artifact. Dry run unless --publish TAG is explicit."""
import argparse
import datetime
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import tempfile
import urllib.request
import zipfile

ROOT = Path(__file__).resolve().parents[1]
REPO = "Jride-Dev/DIYILC"
URL = "https://github.com/" + REPO


def require(ok, message):
    if not ok:
        raise ValueError(message)


def output(*args):
    return subprocess.check_output(args, encoding="utf-8").strip()


def api(path, *args):
    return json.loads(output("gh", "api", "repos/"+REPO+"/"+path, *args))


def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest().upper()


def version_of(path):
    return subprocess.check_output(
        ["powershell.exe", "-NoProfile", "-Command",
         "(Get-Item -LiteralPath $env:DIYILC_VERSION_PROBE).VersionInfo.ProductVersion.Trim()"],
        env={**os.environ, "DIYILC_VERSION_PROBE": str(path)}, text=True).strip()


def validate_smoke(record, version, sha):
    build = record["build"]
    require(record["success"] and build["build_version_matches"] and
            build["application_version"] == version and build["source_commit"] == sha,
            "Packaged source or version mismatch")
    require(record["accepted_assets_hash_verified"] >= 46 and record["ocr"]["available"]
            and record["recognition88a"]["save_reload"] and record["assembly"]["steps"] == 10
            and record["output_networks"]["inspection_steps"] == 7
            and record["output_networks"]["project_unchanged"], "Incomplete application checks")


def validate_reports(app, qa, portable, version, sha, installer_hash):
    tests = app["regression_tests"]
    require(app["git_commit"] == sha and app["application_version"] == version and
            not app["source_changes"] and tests["tests"] > 0 and
            all(tests[k] == 0 for k in ("errors","failures","skipped")), "Regression or source gate failed")
    require(qa["success"] and not qa["bootstrap_only"] and qa["expected_version"] == version and
            qa["installer"] == installer_hash, "Installer acceptance mismatch")
    rows = qa["tests"]
    expected = {"fresh","reinstall","previous-version","upgrade","downgrade-blocked","upgrade-final"}
    if re.fullmatch(r"0\.9\.0-beta\.\d+", version) and int(version.split(".")[-1]) >= 8:
        require(tests["tests"] >= 742, "Test count below beta.8 baseline")
        expected.update({"repair-in-place","beta4-seed","beta4-upgrade","beta4-downgrade-blocked","beta4-final"})
        upgraded = next(row["installed_smoke"] for row in rows if row["scenario"] == "from-beta4")
        validate_smoke(upgraded,version,sha)
        for result in (app["smoke"],portable,upgraded):
            board = result["perfboard"]
            require(board["marked"] == board["steps"] == 30, "Incomplete guided assembly")
    require(expected <= {row["scenario"] for row in rows}, "Missing installer check")
    for scenario in ("fresh","reinstalled","upgraded"):
        item = next(row for row in rows if row["scenario"] == scenario and "installed_smoke" in row)
        validate_smoke(item["installed_smoke"],version,sha)
    validate_smoke(app["smoke"],version,sha)
    validate_smoke(portable,version,sha)


def candidate(run_id, sha, work):
    require(re.fullmatch("[0-9a-f]{40}",sha), "Specify a full source SHA")
    run = api(f"actions/runs/{run_id}")
    require(run["conclusion"] == "success" and run["path"] == ".github/workflows/windows-release.yml"
            and run["head_repository"]["full_name"] == REPO, "Untrusted or failed Windows run")
    if run["head_sha"] != sha:
        parents = api("commits/"+sha)["parents"]
        require(run["event"] == "pull_request" and len(parents)==2 and parents[1]["sha"] == run["head_sha"],
                "Unexpected PR merge commit")
    source = output("git","show",sha+":src/diyilc/__init__.py")
    version = re.search(r'^VERSION = "(\d+\.\d+\.\d+-beta\.\d+)"$',source,re.M)[1]
    require('version = {attr = "diyilc.PEP440_VERSION"}' in output("git","show",sha+":pyproject.toml"),
            "Package version source changed")
    artifacts = api(f"actions/runs/{run_id}/artifacts")["artifacts"]
    artifact, = [a for a in artifacts if a["name"]=="DIYILC-Windows-validated-"+sha and not a["expired"]]
    archive = ROOT/"build"/f"approved-{run_id}.zip"
    if not archive.exists():
        temporary = work/"download.zip"
        with temporary.open("wb") as out:
            subprocess.run(["gh","api",f"repos/{REPO}/actions/artifacts/{artifact['id']}/zip"],
                           stdout=out,check=True)
        require("sha256:"+digest(temporary).lower()==artifact["digest"],"Artifact download failed verification")
        temporary.replace(archive)
    require("sha256:"+digest(archive).lower()==artifact["digest"],"CI artifact hash mismatch")
    with zipfile.ZipFile(archive) as bundle:
        def report(name):
            return json.loads(bundle.read(name))
        meta = report("validation.json")
        require(meta["source_commit"]==sha and meta["run_url"]==f"{URL}/actions/runs/{run_id}"
                and meta["installer_acceptance"] and meta["portable_extracted_smoke"], "Candidate mismatch")
        names = [f"DIYILC-Setup-{version}-x64.exe",f"DIYILC-Portable-{version}-x64.zip"]
        require([meta["installer"],meta["portable"]]==names,"Asset names disagree")
        paths = [work/n for n in names+["SHA256SUMS.txt"]]
        for path in paths:
            with bundle.open(path.name) as source_file, path.open("wb") as dest:
                shutil.copyfileobj(source_file,dest)
        sums = [digest(p)+"  "+p.name for p in paths[:2]]
        require(paths[2].read_text().splitlines()==sums,"Checksums disagree")
        app,qa,portable = map(report,["application-build.json","installer-test.json","portable-smoke.json"])
        validate_reports(app,qa,portable,version,sha,digest(paths[0]))
    require(version_of(paths[0])==version,"Setup product version mismatch")
    with zipfile.ZipFile(paths[1]) as z:
        files = [i.filename for i in z.infolist() if not i.is_dir()]
        require(len(files)==len(set(files))==meta["payload_file_count"] and not z.testzip(),
                "ZIP inventory or CRC mismatch")
        require(all(n.startswith("DIYILC/") and ".." not in n.split("/") and "\\" not in n for n in files)
                and sum(n.endswith(".glb") for n in files)>=app["smoke"]["accepted_assets_hash_verified"]
                and any(n.endswith(".onnx") for n in files) and any(n.endswith("/Qt6Core.dll") for n in files)
                and any("vtkmodules/" in n for n in files) and "DIYILC/_internal/diyilc/catalog.json" in files,
                "Incomplete or invalid portable runtime")
        embedded = json.loads(z.read("DIYILC/_internal/build_info.json"))
        exe = work/"DIYILC.exe"
        exe.write_bytes(z.read("DIYILC/DIYILC.exe"))
        require(embedded["source_commit"]==sha and embedded["application_version"]==version
                and digest(exe)==app["sha256"] and version_of(exe)==version,"Portable EXE mismatch")
    tag = "v"+version
    notes = ROOT/"docs/releases"/(tag+".md")
    require(notes.is_file(), "Release notes missing")
    body = notes.read_text(encoding="utf-8")
    require(all(x in body for x in [sha,version,*names,str(app["regression_tests"]["tests"]),meta["run_url"]]),
            "Notes must identify the version, source, downloads and test run")
    print(tag,sha,*sums,sep="\n",flush=True)
    return tag,paths,notes,app,qa


def check_assets(release, paths):
    assets = {a["name"]:a for a in release["assets"]}
    for path in paths:
        a = assets[path.name]
        require(a["state"]=="uploaded" and a["size"]==path.stat().st_size and
                a["digest"]=="sha256:"+digest(path).lower(), "Release asset mismatch: "+path.name)


def publish(tag,sha,paths,notes):
    require(not output("gh","api","--paginate",f"repos/{REPO}/releases",
                       "--jq",f'.[] | select(.tag_name=="{tag}") | .id'),"Release or draft exists")
    require(not output("gh","api","--paginate",f"repos/{REPO}/git/matching-refs/tags/{tag}",
                       "--jq",f'.[] | select(.ref=="refs/tags/{tag}") | .ref'),"Tag already exists")
    subprocess.run(["gh","release","create",tag,"-R",REPO,"--target",sha,"--draft","--prerelease",
                    "--title",f"DIYILC {tag[1:]} — Windows installer and optional portable ZIP",
                    "--notes-file",notes,*paths],check=True)
    draft = json.loads(output("gh","release","view",tag,"-R",REPO,"--json","databaseId,isDraft"))
    release = api("releases/"+str(draft["databaseId"]))
    require(release["draft"] and release["target_commitish"]==sha and release["body"].strip(),
            "Draft source or notes mismatch")
    check_assets(release,paths)
    api("releases/"+str(release["id"]),"-X","PATCH","-F","draft=false","-F","prerelease=true")


def update_downloads(data):
    readme = ROOT/"README.md"
    text = readme.read_text(encoding="utf-8")
    start, end = "<!-- beta-downloads -->", "<!-- /beta-downloads -->"
    require(text.count(start)==text.count(end)==1, "README release markers missing")
    version = data["version"]
    current = json.loads((ROOT/"website/data/release.json").read_text(encoding="utf-8"))
    def order(label):
        return tuple(map(int,re.findall(r"\d+",label)))
    require(order(version) >= order(current["version"]), "Refusing to downgrade advertised beta")
    if version == current["version"]:
        require(all(current[k]["sha256"] == data[k]["sha256"] for k in ("installer","portable")),
                "Published version already has different binary hashes")
    folder = rf"%LOCALAPPDATA%\Programs\DIYILC-Portable-{version}"
    content = f"""## Windows 11 x64 • {version}

**[Download Windows Installer — Recommended]({data['installer']['url']})** · [Download Portable ZIP]({data['portable']['url']}) · [Installation Instructions](INSTALL.md)

Choose **one** format. Both packages are unsigned. [Check SHA-256]({data['checksumUrl']}) before running. Skip GitHub's Source code archives.

| Format | What to do | Updates |
|---|---|---|
| Installer | Close DIYILC, run Setup and approve administrator access if trusted. | Upgrades in place and preserves projects and settings. |
| Portable ZIP | Extract All into a new empty folder. Keep _internal beside DIYILC.exe. | Use a fresh folder and update your shortcuts. |

For portable, extract to `{folder}` and run `{folder}\\DIYILC\\DIYILC.exe`. Keep projects outside the program folder. [Updating](docs/beta/UPDATING.md)

[Getting Started](docs/beta/QUICK_START.md) · [User Documentation](docs/README.md) · [Report a Bug]({URL}/issues/new/choose) · [Discussions]({URL}/discussions) · [Release Notes]({data['releaseUrl']})
"""
    readme.write_text(text.split(start)[0]+start+"\n"+content+end+text.split(end)[1],encoding="utf-8")
    (ROOT/"website/data/release.json").write_text(json.dumps(data,indent=2)+"\n",encoding="utf-8")


def verify(tag,sha,paths,app,qa,run_id):
    release = api("releases/tags/"+tag)
    require(release["prerelease"] and not release["draft"] and release["tag_name"]==tag
            and api("commits/"+tag)["sha"]==sha,"Published source mismatch")
    check_assets(release,paths)
    data = dict(version=tag[1:],tag=tag,releaseUrl=release["html_url"],platform="Windows 11 x64",
                unsigned=True,checkedAt=str(datetime.date.today()),sourceCommit=sha,validationRun=run_id,
                acceptedAssets=app["smoke"]["accepted_assets_hash_verified"],
                regressionTests=app["regression_tests"]["tests"],installerSteps=len(qa["tests"]))
    for key,path in zip(("installer","portable","checksums"),paths):
        url = URL+"/releases/download/"+tag+"/"+path.name
        print("Verifying public download",url,flush=True)
        with urllib.request.urlopen(url,timeout=180) as stream:
            h = hashlib.sha256()
            size = 0
            while chunk := stream.read(1024*1024):
                size += len(chunk)
                h.update(chunk)
        require(size==path.stat().st_size and h.hexdigest().upper()==digest(path),"Public download mismatch")
        if key=="checksums":
            data["checksumUrl"]=url
        else:
            data[key]=dict(name=path.name,url=url,bytes=size,sha256=digest(path))
    update_downloads(data)
    print(release["html_url"],flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("run",type=int)
    parser.add_argument("source")
    modes = parser.add_mutually_exclusive_group()
    modes.add_argument("--publish",metavar="TAG")
    modes.add_argument("--verify-public",action="store_true")
    args = parser.parse_args()
    os.chdir(ROOT)
    (ROOT/"build").mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(dir=ROOT/"build",prefix="beta-check-") as temp:
        tag,paths,notes,app,qa = candidate(args.run,args.source,Path(temp))
        if args.publish:
            require(args.publish==tag,"Authorization does not match candidate version")
            from release_sync import check_phases, check_run, in_main
            check_phases()
            check_run(api(f"actions/runs/{args.run}"), args.source)
            require(in_main(args.source), "Release commit is absent from main")
            publish(tag,args.source,paths,notes)
        if args.verify_public or args.publish:
            verify(tag,args.source,paths,app,qa,args.run)


if __name__=="__main__":
    main()
