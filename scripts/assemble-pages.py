#!/usr/bin/env python3
"""Plan immutable builds and assemble static outputs without running branch code."""
import argparse
import hashlib
import html
import json
from pathlib import Path
import re
import shutil
import subprocess
from urllib.parse import quote

BASE = '/network-specs'
ORIGIN = 'https://openagrinet.github.io'
TEXT = {'.html', '.json', '.jsonld', '.yaml', '.yml', '.md', '.txt'}


def branch_path(branch):
    parts = branch.split('/')
    if any(part in ('', '.', '..') for part in parts) or '\\' in branch:
        raise ValueError('Unsafe branch path')
    if parts[0] in ('index.html', 'manifest.json'):
        raise ValueError('Reserved preview path')
    return branch


def plan():
    refs = subprocess.check_output(['git', 'for-each-ref',
        '--format=%(refname:strip=3) %(objectname)', 'refs/remotes/origin'], text=True)
    entries = []
    for line in refs.splitlines():
        branch, sha = line.split(' ', 1)
        if branch in ('HEAD', 'gh-pages'):
            continue
        files = subprocess.check_output(['git', 'ls-tree', '-r', '--name-only', sha, '--', 'schema'], text=True)
        if not any(name.endswith('/profile.json') for name in files.splitlines()):
            continue
        path = '' if branch == 'main' else 'previews/' + branch_path(branch)
        entries.append({'branch': branch, 'sha': sha, 'path': path,
            'base': BASE + ('/' + quote(path, safe='/-._') if path else ''),
            'artifact': 'site-' + hashlib.sha256(branch.encode()).hexdigest()})
    if not any(entry['branch'] == 'main' for entry in entries):
        raise ValueError('Missing production build')
    main = next(e['sha'] for e in entries if e['branch'] == 'main')
    tags = subprocess.check_output(['git', 'tag', '--merged', main, '--sort=-version:refname'], text=True)
    for tag in tags.splitlines():
        if not re.fullmatch(r'v[0-9]+\.[0-9]+(?:\.[0-9]+)?', tag):
            continue
        sha = subprocess.check_output(['git', 'rev-parse', f'refs/tags/{tag}^{{commit}}'], text=True).strip()
        path = 'releases/' + tag
        entries.append({'branch': tag, 'release': True, 'sha': sha, 'path': path,
            'base': BASE + '/' + path,
            'artifact': 'site-release-' + tag})
    return {'include': entries}


def copy_static(source, destination):
    if not (source / 'schema/index.html').is_file():
        raise ValueError('Missing schema index')
    for path in source.rglob('*'):
        if path.is_symlink() or not (path.is_file() or path.is_dir()):
            raise ValueError('Only regular files and directories may be published')
        relative = path.relative_to(source)
        if relative.parts[0] in ('previews', 'releases') or any(part.startswith('.') for part in relative.parts):
            raise ValueError('Nested previews and hidden files may not be published')
        if path.is_file():
            target = destination / relative
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(path, target)


def release_picker(current, relative, targets, artifacts):
    options = []
    if current not in targets:
        options.append('<option selected disabled>Preview</option>')
    for target in targets:
        label = target['branch'] if target.get('release') else 'Main'
        selected = ' selected' if current == target else ''
        page = relative if (artifacts / target['artifact'] / relative).is_file() else Path('schema/index.html')
        url = target['base'].rstrip('/') + '/' + quote(page.as_posix().removesuffix('index.html') if page.name == 'index.html' else page.as_posix())
        options.append(f'<option value="{url}"{selected}>{label}</option>')
    return ('<label style="display:inline-flex;align-items:center;gap:.4rem;color:#dce4ef;font-size:.875rem">Release '
            '<select style="font:inherit;color:white;background:#14213d;border:1px solid #8494ae;border-radius:4px;padding:3px 6px" '
            'onchange="location.assign(this.value)">' + ''.join(options) + '</select></label>')


def assemble(matrix, artifacts, output):
    if output.exists():
        raise ValueError('Output must be a fresh directory')
    entries = matrix['include']
    manifest = {'production': next(e['sha'] for e in entries if e['branch'] == 'main'), 'previews': []}
    releases = []
    targets = [e for e in entries if e['branch'] == 'main'] + [e for e in entries if e.get('release')]
    for entry in sorted(entries, key=lambda e: e['branch'] != 'main'):
        destination = output / entry['path']
        copy_static(artifacts / entry['artifact'], destination)
        # Add navigation after building so older tags need no layout changes.
        for page in destination.rglob('*.html'):
            text = page.read_text()
            nav = re.search(r'<nav\b[^>]*class="site-nav"[^>]*>', text)
            if nav:
                picker = release_picker(entry, page.relative_to(destination), targets, artifacts)
                page.write_text(text[:nav.end()] + picker + text[nav.end():])
        if entry['branch'] == 'main':
            continue
        base = entry['base']
        release = entry.get('release', False)
        label, index = ('Release', 'releases') if release else ('Preview', 'previews')
        banner = (f'<aside class="preview-banner" style="padding:12px;background:#fff3cd;color:#222">'
            f'{label}: {html.escape(entry["branch"])} · {entry["sha"][:12]} · '
            f'<a href="{BASE}/">Production</a> · <a href="{BASE}/{index}/">All {index}</a></aside>')
        for path in destination.rglob('*'):
            if path.is_file() and path.suffix.lower() in TEXT:
                text = path.read_text()
                for directory in ('schema', 'api', 'api-schemas', 'api-specs'):
                    text = text.replace(f'{ORIGIN}{BASE}/{directory}/', f'{ORIGIN}{base}/{directory}/')
                if path.suffix == '.html':
                    text = re.sub(r'(<body\b[^>]*>)', lambda m: m[0] + banner, text, count=1)
                    if not release:
                        text = text.replace('</head>', '<meta name="robots" content="noindex,nofollow"></head>', 1)
                path.write_text(text)
        if release:
            releases.append({'tag': entry['branch'], 'commit': entry['sha'], 'url': base + '/'})
        else:
            manifest['previews'].append({'branch': entry['branch'], 'commit': entry['sha'], 'url': base + '/'})
    directory = output / 'releases'
    directory.mkdir(exist_ok=True)
    links = ''.join(f'<li><a href="{e["url"]}">{e["tag"]}</a> <code>{e["commit"][:12]}</code></li>' for e in releases)
    (directory / 'index.html').write_text(f'<!doctype html><title>Schema releases</title><h1>Schema releases</h1><a href="{BASE}/">Production</a><ul>{links}</ul>')
    (directory / 'manifest.json').write_text(json.dumps({'releases': releases}, indent=2) + '\n')
    previews = output / 'previews'
    previews.mkdir(exist_ok=True)
    for entry in manifest['previews']:
        old = re.sub(r'[^a-zA-Z0-9_-]+', '-', entry['branch']).strip('-')[:60] or 'branch'
        old += '-' + hashlib.sha256(entry['branch'].encode()).hexdigest()[:8]
        if any(e['branch'].split('/')[0] == old for e in entries):
            continue
        target = html.escape(entry['url'], quote=True)
        (previews / old).mkdir(exist_ok=True)
        (previews / old / 'index.html').write_text(f'<!doctype html><meta http-equiv="refresh" content="0;url={target}"><a href="{target}">Open preview</a>')
    links = ''.join(f'<li><a href="{html.escape(e["url"], quote=True)}">{html.escape(e["branch"])}</a> <code>{e["commit"][:12]}</code></li>' for e in manifest['previews'])
    (previews / 'index.html').write_text('<!doctype html><title>Branch previews</title><meta name="robots" content="noindex,nofollow"><h1>Branch previews</h1><p>Each preview uses its branch’s layouts and contracts.</p><ul>' + links + '</ul>')
    (previews / 'manifest.json').write_text(json.dumps(manifest, indent=2) + '\n')


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('command', choices=['plan', 'assemble'])
    parser.add_argument('--matrix')
    parser.add_argument('--artifacts', type=Path)
    parser.add_argument('--output', type=Path)
    args = parser.parse_args()
    if args.command == 'plan':
        print(json.dumps(plan(), separators=(',', ':')))
    else:
        assemble(json.loads(args.matrix), args.artifacts, args.output)
