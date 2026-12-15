import importlib.util
import json
from pathlib import Path
import tempfile
import unittest
import subprocess

spec = importlib.util.spec_from_file_location('assembly', Path(__file__).with_name('assemble-pages.py'))
assembly = importlib.util.module_from_spec(spec)
spec.loader.exec_module(assembly)


class AssemblyTests(unittest.TestCase):
    def test_release_and_same_named_branch(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            def git(*args):
                return subprocess.check_output(['git', *args], cwd=root, text=True).strip()
            git('init', '-q')
            (root/'schema').mkdir()
            (root/'schema/profile.json').write_text('{}')
            git('add', 'schema')
            # Build a throwaway history without signing or creating a user commit.
            from unittest.mock import patch
            with patch.dict('os.environ', GIT_AUTHOR_NAME='Test', GIT_AUTHOR_EMAIL='test@example.org',
                            GIT_COMMITTER_NAME='Test', GIT_COMMITTER_EMAIL='test@example.org'):
                sha = git('commit-tree', git('write-tree'), '-m', 'fixture')
                other = git('commit-tree', git('write-tree'), '-m', 'unmerged')
                tag = subprocess.check_output(['git', 'mktag'], cwd=root, text=True,
                    input=f'object {sha}\ntype commit\ntag v0.1\ntagger Test <test@example.org> 1700000000 +0000\n\nfixture\n')
                git('update-ref', 'refs/tags/v0.1', tag.strip())
                git('update-ref', 'refs/tags/v1.2.3', sha)
                git('update-ref', 'refs/tags/v2.0', other)
                git('update-ref', 'refs/tags/v1-dev', sha)
            for name in ('main', 'v0.1'):
                git('update-ref', 'refs/remotes/origin/' + name, sha)
            run = subprocess.check_output
            with patch.object(assembly.subprocess, 'check_output', side_effect=lambda args, **kw: run(args, cwd=root, **kw)):
                matrix = assembly.plan()
            entries = matrix['include']
            self.assertEqual({e['path'] for e in entries}, {'', 'previews/v0.1', 'releases/v0.1', 'releases/v1.2.3'})
            for e in entries:
                self.assertEqual(e['sha'], sha)
                site = root/e['artifact']/'schema'
                site.mkdir(parents=True)
                (site/'index.html').write_text('<body><div class="site-footer__inner"></div>https://openagrinet.github.io/network-specs/schema/a</body>')
                if not e['path']:
                    (site/'new.html').write_text('<div class="site-footer__inner"></div>')
            assembly.assemble(matrix, root, root/'output')
            page = (root/'output/releases/v0.1/schema/index.html').read_text()
            self.assertIn('Release: v0.1', page)
            self.assertIn('value="/network-specs/releases/v0.1/schema/" selected>v0.1', page)
            self.assertIn('>Previews</a>', page)
            self.assertNotIn('>Releases</a>', page)
            self.assertIn('value="/network-specs/schema/">Main', page)
            self.assertIn('value="/network-specs/releases/v0.1/schema/"', (root/'output/schema/new.html').read_text())
            self.assertIn('selected disabled>Preview', (root/'output/previews/v0.1/schema/index.html').read_text())
            self.assertIn('/releases/v0.1/schema/a', page)
            self.assertEqual(len(json.loads((root/'output/previews/manifest.json').read_text())['previews']), 1)

    def test_branch_paths(self):
        self.assertEqual(assembly.branch_path('fix/a'), 'fix/a')
        for branch in ('../a', '/a', 'a//b', 'a\\b', 'index.html', 'manifest.json/a'):
            with self.assertRaises(ValueError):
                assembly.branch_path(branch)

    def test_branch_layout_preserved_and_root_isolated(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            entries = []
            for branch, artifact, path in [('main', 'main-site', ''), ('feature', 'branch-site', 'previews/feature')]:
                source = root / artifact / 'schema'
                source.mkdir(parents=True)
                (source / 'index.html').write_text('<html><head></head><body class="site">' + branch + '</body></html>')
                entries.append(dict(branch=branch, artifact=artifact, path=path, sha='a'*40, base='/network-specs/' + path))
            assembly.assemble({'include': entries}, root, root/'output')
            self.assertNotIn('Preview:', (root/'output/schema/index.html').read_text())
            preview = (root/'output/previews/feature/schema/index.html').read_text()
            self.assertIn('Preview: feature', preview)
            self.assertIn('class="site"', preview)
            self.assertIn('feature</body>', preview)
            self.assertEqual(json.loads((root/'output/previews/manifest.json').read_text())['previews'][0]['branch'], 'feature')

    def test_links_and_nested_previews_rejected(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            source = root/'source'
            (source/'schema').mkdir(parents=True)
            (source/'schema/index.html').write_text('test')
            (source/'bad').symlink_to('/etc/passwd')
            with self.assertRaises(ValueError):
                assembly.copy_static(source, root/'output')
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root/'source/schema').mkdir(parents=True)
            (root/'source/schema/index.html').write_text('test')
            (root/'source/previews').mkdir()
            with self.assertRaises(ValueError):
                assembly.copy_static(root/'source', root/'output')
