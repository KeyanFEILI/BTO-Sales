"""Private-prefill and form-contract checks using standard-library tools."""
import importlib.util
import json
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location('prepare_form', ROOT / 'skills/company-finder/scripts/prepare_form.py')
PREPARE = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(PREPARE)


class FormTests(unittest.TestCase):
    def test_fresh_form_from_installed_cache_is_copied_to_chat_path(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            cached_skill = root / 'plugin-cache/bto-sales/version/skills/company-finder'
            (cached_skill / 'assets').mkdir(parents=True)
            (cached_skill / 'scripts').mkdir()
            shutil.copyfile(PREPARE.ASSET, cached_skill / 'assets/questionnaire.html')
            cached_helper = cached_skill / 'scripts/prepare_form.py'
            shutil.copyfile(Path(PREPARE.__file__), cached_helper)
            output = root / 'chat-visualizations/company-finder-form.html'
            result = subprocess.run([sys.executable, str(cached_helper), '--output', str(output)],
                                    text=True, capture_output=True, encoding='utf-8', timeout=30)
            self.assertEqual(result.returncode, 0, result.stderr)
            reference = json.loads(result.stdout)
            self.assertEqual(reference, {'path': output.resolve().as_posix()})
            self.assertNotIn('\\', reference['path'])
            self.assertTrue(Path(reference['path']).is_file())
            self.assertFalse(Path(reference['path']).is_relative_to(cached_skill))
            self.assertIn('bto_prospecting_brief', output.read_text(encoding='utf-8'))
            self.assertEqual((cached_skill / 'assets/questionnaire.html').read_bytes(), PREPARE.ASSET.read_bytes())

    def test_partial_answers_are_private_data_and_do_not_modify_asset(self):
        original = PREPARE.ASSET.read_bytes()
        answers = {'services': ['PMO / Project & Programme Management', 'Data & AI Strategy'], 'geographyOverride': 'Berlin',
                   'companyNames': '</script><script>untrusted()</script>',
                   'specificRoles': 'Business Analyst'}
        with tempfile.TemporaryDirectory() as folder:
            result = PREPARE.prepare(Path(folder) / 'form.html', answers).read_text(encoding='utf-8')
        match = re.search(r'<script id="bto-prospect-initial" type="application/json">(.*?)</script>', result, re.S)
        self.assertIsNotNone(match)
        decoded = json.loads(match.group(1))
        self.assertEqual(decoded, dict(answers, kind='bto_prospecting_brief'))
        self.assertNotIn('<script>', match.group(1))
        self.assertEqual(PREPARE.ASSET.read_bytes(), original)

    def test_prefills_cannot_be_written_into_plugin(self):
        with self.assertRaises(ValueError):
            PREPARE.prepare(ROOT / 'private-form.html', {'companyNames': 'Fictional Test SA'})

    def test_non_object_answers_are_rejected(self):
        with tempfile.TemporaryDirectory() as folder, self.assertRaises(ValueError):
            PREPARE.prepare(Path(folder) / 'form.html', ['AI Act'])

    @unittest.skipUnless(shutil.which('node'), 'Node.js is needed for JavaScript contract tests')
    def test_client_validation_and_submission_contract(self):
        result = subprocess.run(['node', '--test', str(ROOT / 'tests/test_questionnaire.cjs')],
                                text=True, capture_output=True, encoding='utf-8', timeout=30)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)


if __name__ == '__main__':
    unittest.main()
