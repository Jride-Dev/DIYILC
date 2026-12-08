"""Validate maintained public Markdown links, images and Wiki navigation offline."""
from pathlib import Path
import re
from urllib.parse import unquote, urlsplit

ROOT = Path(__file__).resolve().parents[1]
PUBLIC_DIRS = ('getting-started', 'user-guide', 'components', 'wiring', 'schematics',
               'developers', 'troubleshooting', 'wiki-source', 'assets')

def main():
    files = [ROOT / p for p in ('README.md', 'CONTRIBUTING.md', 'CODE_OF_CONDUCT.md',
             'SECURITY.md', 'CHANGELOG.md', 'docs/README.md', 'docs/SUPPORT.md',
             'docs/BETA_TESTING.md', 'docs/RELEASE_NOTES.md', 'docs/ROADMAP.md',
             'docs/phase8_7_github_report.md', '.github/PULL_REQUEST_TEMPLATE.md')]
    for folder in PUBLIC_DIRS:
        files.extend((ROOT / 'docs' / folder).rglob('*.md'))
    errors = []
    links = 0
    for file in files:
        if not file.exists():
            errors.append(f'Missing document: {file.relative_to(ROOT)}')
            continue
        content = file.read_text(encoding='utf-8')
        if content.count('```') % 2:
            errors.append(f'Unclosed code fence: {file.relative_to(ROOT)}')
        for target in re.findall(r'!?\[[^\]]*\]\(([^)]+)\)', content):
            target = target.strip('<>')
            if urlsplit(target).scheme or target.startswith('#'):
                continue
            links += 1
            path = unquote(target.split('#')[0])
            dest = file.parent / path
            if file.parent.name == 'wiki-source' and not dest.suffix:
                dest = dest.with_suffix('.md')
            if not dest.exists():
                errors.append(f'{file.relative_to(ROOT)} -> {target}')
    print(f'Checked {len(files)} maintained Markdown documents and {links} local links')
    for error in errors:
        print(error)
    return bool(errors)

if __name__ == '__main__':
    raise SystemExit(main())
