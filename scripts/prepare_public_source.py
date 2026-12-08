"""Prepare an additive, audited Git tree without changing the checkout or index.

No push, tag, merge or release is performed. Local development history stays local.
Only tracked application inputs and explicitly maintained public docs are selected.
"""
from pathlib import Path
import hashlib
import json
import os
import re
import subprocess

ROOT = Path(__file__).resolve().parents[1]
BASELINE = 'd267a2ffdaab2e51961ec8522cd2e4feadb98572'
DOC_DIRS = ('docs/assets/', 'docs/beta/', 'docs/getting-started/', 'docs/user-guide/',
            'docs/components/', 'docs/wiring/', 'docs/schematics/', 'docs/developers/',
            'docs/troubleshooting/', 'docs/wiki-source/', 'docs/research/')
DOC_FILES = {'docs/README.md', 'docs/SUPPORT.md', 'docs/BETA_TESTING.md',
             'docs/RELEASE_NOTES.md', 'docs/ROADMAP.md', 'docs/architecture.md',
             'docs/project_format.md', 'docs/electrical_model.md',
             'docs/BUILD_STORAGE_POLICY.md', 'docs/BUILD_BETA.md',
             'docs/phase8_asset_manifest.json', 'docs/phase8_7_github_report.md',
             'docs/releases/v0.9.0-beta.1.md'}
ROOT_FILES = {'.gitattributes', '.gitignore', 'README.md', 'LICENSE', 'pyproject.toml',
              'CONTRIBUTING.md', 'CODE_OF_CONDUCT.md', 'SECURITY.md', 'CHANGELOG.md'}

def git(*args, data=None, env=None):
    return subprocess.check_output(['git', *args], cwd=ROOT, input=data, env=env)

def selected(name):
    return (name in ROOT_FILES or name in DOC_FILES or
            name.startswith(('.github/', 'src/', 'tests/', 'examples/', 'assets/source/',
                             'scripts/', *DOC_DIRS)))

def main():
    stage = ROOT / 'build/phase87'
    stage.mkdir(parents=True, exist_ok=True)
    tracked = git('ls-files', '-z').decode().split('\0')[:-1]
    names = sorted(n for n in tracked if selected(n))
    patterns = {
        'private key': rb'-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----',
        'GitHub credential': rb'(?<![A-Za-z0-9])gh[pousr]_[A-Za-z0-9]{30,}(?![A-Za-z0-9])',
        'AWS key': rb'(?<![A-Za-z0-9])AKIA[0-9A-Z]{16}(?![A-Za-z0-9])',
        'Stripe secret': rb'(?<![A-Za-z0-9])sk_live_[A-Za-z0-9]{16,}(?![A-Za-z0-9])',
    }
    files = []
    entries = []
    published_oids = {}
    index_modes = {line.split('\t', 1)[1]: line.split()[0]
                   for line in git('ls-files', '-s').decode().splitlines()}
    for name in names:
        path = ROOT / name
        if path.is_symlink() or path.suffix.lower() in ('.exe', '.dll', '.zip', '.pfx', '.pem', '.key', '.env'):
            raise ValueError(f'Unexpected publication input: {name}')
        data = path.read_bytes()
        if len(data) > 100 * 1024**2:
            raise ValueError(f'GitHub oversized blob: {name}')
        if any(re.search(pat, data) for pat in patterns.values()):
            raise ValueError(f'Credential-pattern match; inspect privately: {name}')
        # Honor established text normalization; binary corpus data stays literal.
        oid = git('hash-object', '-w', '--path', name, '--stdin', data=data).decode().strip()
        mode = index_modes[name]
        published_oids[name] = oid
        entries.append(f'{mode} {oid}\t{name}\0'.encode())
        files.append({'path': name, 'bytes': len(data), 'sha256': hashlib.sha256(data).hexdigest()})
    original = {line.split('\t', 1)[1]: line.split()[2]
                for line in git('ls-tree', '-r', BASELINE).decode().splitlines()}
    critical = [n for n in original if n.startswith(('src/', 'tests/', 'examples/', 'assets/source/'))]
    for name in critical:
        if name not in names:
            raise ValueError(f'Application input omitted: {name}')
        if original[name] != published_oids[name]:
            raise ValueError(f'Frozen application input changed: {name}')
    # A unique temporary index leaves the user's current index untouched.
    import uuid
    env = dict(os.environ, GIT_INDEX_FILE=str(stage / ('public-index-' + uuid.uuid4().hex)))
    git('read-tree', '--empty', env=env)
    git('update-index', '-z', '--index-info', data=b''.join(entries), env=env)
    tree = git('write-tree', env=env).decode().strip()
    result = {'tree': tree, 'baseline_source': BASELINE, 'files': files,
              'file_count': len(files), 'bytes': sum(f['bytes'] for f in files),
              'frozen_inputs_byte_identical': len(critical),
              'credential_pattern_matches': 0,
              'excluded_tracked': sorted(set(tracked) - set(names)),
              'local_history_published': False}
    (stage / 'publication_inventory.json').write_text(json.dumps(result, indent=2), encoding='utf-8')
    print(json.dumps({k:v for k,v in result.items() if k not in ('files','excluded_tracked')}, indent=2))

if __name__ == '__main__':
    main()
