"""Offline publication checks; fixtures are not research results."""
import contextlib
import gzip
import importlib.util
import io
import json
from pathlib import Path
import tempfile
import unittest


SOURCE = Path(__file__).resolve().parents[1] / 'publish_results.py'


class PublicationTests(unittest.TestCase):
    def setUp(self):
        spec = importlib.util.spec_from_file_location('publication_under_test', SOURCE)
        self.publisher = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(self.publisher)
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        root = Path(self.temporary.name)
        self.publisher.ROOT = root / 'study'
        self.publisher.REPO = root / 'checkout'
        self.publisher.DESTINATION = self.publisher.REPO / self.publisher.PREFIX
        self.publisher.META = self.publisher.DESTINATION / 'publication'
        self.publisher.ROOT.mkdir()

    def artifact(self, relative, contents=b'engineering fixture'):
        path = self.publisher.ROOT / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(contents)
        return path

    def prepare(self):
        with contextlib.redirect_stdout(io.StringIO()):
            self.publisher.prepare()

    def test_arbitrary_credentials_and_nested_json_are_redacted(self):
        fixtures = [
            b'{"headers":{"Authorization":"REDACTED_CREDENTIAL"}}',
            b'{"refresh_token":"REDACTED_CREDENTIAL","x-api-key":"REDACTED_CREDENTIAL"}',
            json.dumps({'trajectory': json.dumps({'id_token': 'REDACTED_CREDENTIAL'})}).encode(),
            b'Authorization: REDACTED_CREDENTIAL\n',
            b'Proxy-Authorization: REDACTED_CREDENTIAL\n',
            b'api_key: opaque_yaml_fixture\n',
            b'export OPENAI_API_KEY="opaque_environment_fixture"\n',
            b'{"Cookie":"REDACTED_CREDENTIAL"}',
        ]
        for raw in fixtures:
            with self.subTest(raw=raw):
                public, count = self.publisher.redact(raw)
                self.assertNotIn(b'opaque_', public)
                self.assertGreater(count, 0)
                if raw.startswith(b'{'):
                    json.loads(public)

    def test_prompt_cost_and_local_placeholder_are_preserved(self):
        raw = json.dumps({'prompt': 'Preserve the actual failed attempt.',
                          'authorization': 'The user requested this experiment.',
                          'api_key': 'local-scene',
                          'usage': {'input_tokens': 31, 'output_tokens': 7},
                          'access_token': 'REDACTED_CREDENTIAL'}).encode()
        public, count = self.publisher.redact(raw)
        record = json.loads(public)
        self.assertEqual(record['prompt'], 'Preserve the actual failed attempt.')
        self.assertEqual(record['authorization'], 'The user requested this experiment.')
        self.assertEqual(record['usage'], {'input_tokens': 31, 'output_tokens': 7})
        self.assertEqual(record['api_key'], 'local-scene')
        self.assertEqual(count, 1)

    def test_authentication_files_and_runtime_homes_are_excluded(self):
        for name in ['auth.json', '.netrc', 'id_rsa', 'id_ed25519',
                     'sol/study/runs/B00/student/backend_home/auth.json',
                     'sol/study/runs/B00/evaluation/human_review/review/runtime/backend_home/auth.json',
                     'runtime/.codex/auth.json', '.env']:
            with self.subTest(name=name):
                self.assertEqual(self.publisher.policy(self.artifact(name))[0], 'excluded')
        selected, _, _ = self.publisher.inventory()
        self.assertEqual(selected, [])

    def test_actual_results_images_and_failures_are_selected(self):
        names = [
            'versions/V001/run_comparison.py', 'prompts/review.txt',
            'preflight/failure.json', 'inputs/reference.png',
            'sol/study/runs/N01/student/workspace/candidate.png',
            'sol/study/runs/N01/student/workspace/build.py',
            'sol/study/runs/N01/student/capture/trajs.json',
            'sol/study/runs/N01/student/bridge/model_requests.jsonl',
            'sol/study/runs/N01/student/status.json',
            'sol/study/runs/N01/student/costs.json',
            'sol/study/research/teacher-N01/session/workspace/hint.md',
            'sol/study/runs/N01/evaluation/feedback.json',
            'sol/study/runs/N01/evaluation-continued-01/feedback.json',
            'sol/study/runs/N01/evaluation/technical/evidence/diagnostic.png',
            'sol/study/runs/N01/evaluation/human_review/review/evidence/inspection.png',
            'sol/study/runs/N01/evaluation/human_review/review/runtime/capture/trajs.json',
        ]
        self.artifact('sol/study/runs/N01/evaluation/human_review/review/runtime/capture/marker.json')
        for name in names:
            with self.subTest(name=name):
                self.assertEqual(self.publisher.policy(self.artifact(name))[0], 'selected')

    def test_gt_repeated_views_and_large_scene_versions_remain_indexed(self):
        for name in ['inputs/development_gt/scene.blend',
                     'inputs/development_gt/GT.json',
                     'legacy_code_archive/source.py',
                     'sol/study/research/teacher-N01/evidence/001/build.py',
                     'sol/study/runs/N01/student/source_snapshot/harness/run.py',
                     'sol/study/runs/N01/student/workspace/candidate.blend']:
            with self.subTest(name=name):
                self.assertEqual(self.publisher.policy(self.artifact(name))[0], 'local')
        scene = self.artifact('sol/study/runs/N01/student/workspace/scene.blend')
        self.assertEqual(self.publisher.policy(scene)[0], 'selected')
        with scene.open('wb') as stream:
            stream.truncate(21 * 1024 ** 2)
        self.assertEqual(self.publisher.policy(scene)[0], 'local')

    def test_recovery_final_scene_is_published_without_selecting_auxiliary_states(self):
        base = 'astra/study/runs/H03/student-continued-01/workspace/'
        for name in ['scene.blend', 'initial.blend']:
            self.assertEqual(self.publisher.policy(self.artifact(base + name))[0], 'selected')
        self.assertEqual(self.publisher.policy(self.artifact(base + 'candidate.blend'))[0], 'local')

    def test_prepare_only_touches_own_prefix_and_preserves_sources(self):
        raw = b'{"status":"failed","access_token":"REDACTED_CREDENTIAL","input_tokens":17}'
        source = self.artifact('attempt/status.json', raw)
        self.artifact('attempt/backend_home/auth.json', b'opaque_auth_file_fixture')
        self.artifact('legacy_code_archive/old.py')
        sibling = self.publisher.REPO / 'unrelated-working-file.txt'
        sibling.parent.mkdir(parents=True)
        sibling.write_text('keep existing work')
        self.prepare()
        published = self.publisher.DESTINATION / 'attempt/status.json'
        self.assertEqual(json.loads(published.read_text())['status'], 'failed')
        self.assertNotIn('opaque_', published.read_text())
        self.assertEqual(source.read_bytes(), raw)
        self.assertFalse((self.publisher.DESTINATION / 'attempt/backend_home/auth.json').exists())
        self.assertFalse((self.publisher.DESTINATION / 'legacy_code_archive/old.py').exists())
        self.assertTrue(json.loads((self.publisher.META / 'local-files.json').read_text()))
        source.unlink()
        self.prepare()
        self.assertFalse(published.exists())
        self.assertEqual(sibling.read_text(), 'keep existing work')

    def test_gzip_publication_redacts_before_compressing(self):
        self.publisher.COMPRESS_TEXT_BYTES = 1
        raw = b'{"refresh_token":"REDACTED_CREDENTIAL","status":"interrupted"}'
        self.artifact('attempt/request.json', raw)
        self.prepare()
        published = self.publisher.DESTINATION / 'attempt/request.json.gz'
        with gzip.open(published, 'rb') as stream:
            record = json.loads(stream.read())
        self.assertEqual(record['refresh_token'], 'REDACTED_CREDENTIAL')
        self.assertEqual(record['status'], 'interrupted')

    def test_relative_markdown_uses_gzip_mapping_and_keeps_url_suffix(self):
        raw = b'{"padding":"' + b'x' * self.publisher.COMPRESS_TEXT_BYTES + b'"}'
        data = self.artifact('results full.json', raw)
        self.artifact('inputs/reference.png')
        original = ('[result](../results%20full.json?raw=1#events)\n'
                    '[title](<../results full.json> "Original title")\n'
                    '![reference](../inputs/reference.png)\n')
        document = self.artifact('reports/report.md', original.encode())
        self.prepare()
        public = (self.publisher.DESTINATION / 'reports/report.md').read_text()
        self.assertIn('(../results%20full.json.gz?raw=1#events)', public)
        self.assertIn('(<../results%20full.json.gz> "Original title")', public)
        self.assertIn('(../inputs/reference.png)', public)
        self.assertEqual(document.read_text(), original)
        self.assertEqual(data.read_bytes(), raw)
        with gzip.open(self.publisher.DESTINATION / 'results full.json.gz', 'rb') as stream:
            self.assertEqual(stream.read(), raw)

    def test_html_href_and_src_use_mapping_with_query_and_fragment(self):
        self.artifact('results.json', b'x' * (self.publisher.COMPRESS_TEXT_BYTES + 1))
        picture = self.artifact('inputs/reference image.png')
        original = ('<a href="results.json?raw=1&amp;download=1#events">Results</a>'
                    "<a HREF='results.json#another'>More</a>"
                    f'<img src="{picture}"><a href="#local">Local</a>')
        source = self.artifact('REPORT.html', original.encode())
        self.prepare()
        public = (self.publisher.DESTINATION / 'REPORT.html').read_text()
        self.assertIn('href="results.json.gz?raw=1&amp;download=1#events"', public)
        self.assertIn("HREF='results.json.gz#another'", public)
        self.assertIn('src="inputs/reference%20image.png"', public)
        self.assertIn('href="#local"', public)
        self.assertEqual(source.read_text(), original)

    def test_absolute_markdown_and_local_only_links_keep_original_mapping(self):
        data = self.artifact('results.json', b'x' * (self.publisher.COMPRESS_TEXT_BYTES + 1))
        local = self.artifact('legacy_code_archive/old.py')
        outside = self.publisher.ROOT.parent / 'outside.json'
        original = (f'[data]({data}:12?raw=1#events)\n'
                    f'[local]({local})\n[outside]({outside})\n'
                    f'<a href="{data}#events">Embedded HTML</a>')
        self.artifact('README.md', original.encode())
        self.prepare()
        public = (self.publisher.DESTINATION / 'README.md').read_text()
        self.assertIn('(results.json.gz?raw=1#events)', public)
        self.assertIn('(publication/local-files.json)', public)
        self.assertIn('(publication/external-references.json)', public)
        self.assertIn('href="results.json.gz#events"', public)
        external = json.loads((self.publisher.META / 'external-references.json').read_text())
        self.assertEqual([row['source'] for row in external], [str(outside)])

    def test_nonlocal_urls_and_same_document_references_are_unchanged(self):
        original = ('[web](https://example.org/results.json?raw=1#events)\n'
                    '[mail](mailto:review@example.org)\n[anchor](#section)\n'
                    '[query](?view=all#section)\n[cdn](//example.org/image.png)\n'
                    '<a href="https://example.org/?a=1&amp;b=2#section">Web</a>'
                    '<img src="data:image/png;base64,Zml4dHVyZQ==">')
        self.artifact('README.md', original.encode())
        self.prepare()
        self.assertEqual((self.publisher.DESTINATION / 'README.md').read_text(), original)
        self.assertEqual(json.loads((self.publisher.META / 'external-references.json').read_text()), [])


if __name__ == '__main__':
    unittest.main()
