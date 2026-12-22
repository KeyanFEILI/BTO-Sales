"""Offline packaging checks; behavior is evaluated with scenarios.md."""
import json
from pathlib import Path
import re
import unittest

ROOT = Path(__file__).resolve().parents[1]


class PackageTests(unittest.TestCase):
    def test_marketplace_resolves_the_separate_plugin(self):
        market = json.loads((ROOT / '.agents/plugins/marketplace.json').read_text(encoding='utf-8'))
        self.assertEqual(market['name'], 'bto-sales-marketplace')
        self.assertEqual(len(market['plugins']), 1)
        entry = market['plugins'][0]
        self.assertEqual(entry['source']['source'], 'local')
        package = (ROOT / entry['source']['path']).resolve()
        self.assertTrue(package.is_relative_to(ROOT))
        manifest = json.loads((package / 'plugin.json').read_text(encoding='utf-8'))
        self.assertEqual(manifest['name'], entry['name'])
        self.assertEqual(manifest['name'], 'bto-sales')
        self.assertRegex(manifest['version'], r'^\d+\.\d+\.\d+$')

    def test_skill_discovery_and_invocation_metadata(self):
        skills = list((ROOT / 'skills').glob('*/SKILL.md'))
        self.assertEqual(len(skills), 1)
        skill = skills[0]
        text = skill.read_text(encoding='utf-8')
        header = re.match(r'\A---\n(.*?)\n---\n', text, re.S)
        self.assertIsNotNone(header)
        name = re.search(r'^name: ([a-z0-9-]+)$', header.group(1), re.M)
        self.assertIsNotNone(name)
        self.assertEqual(name.group(1), 'company-finder')
        self.assertEqual(name.group(1), skill.parent.name)
        self.assertRegex(header.group(1), r'(?m)^description: \S.+$')
        ui = (skill.parent / 'agents/openai.yaml').read_text(encoding='utf-8')
        self.assertIn('display_name: "Company Finder"', ui)
        self.assertIn('default_prompt: "Use $company-finder ', ui)
        manifest = json.loads((ROOT / 'plugin.json').read_text(encoding='utf-8'))
        prompts = manifest['extensions']['com.openai']['interface']['defaultPrompt']
        self.assertTrue(prompts)
        self.assertTrue(all(prompt.startswith('Use $company-finder ') for prompt in prompts))

    def test_local_document_links_stay_in_the_package_and_resolve(self):
        for document in ROOT.rglob('*.md'):
            text = document.read_text(encoding='utf-8')
            for target in re.findall(r'\[[^\]]*\]\(([^)]+)\)', text):
                if '://' in target or target.startswith('#'):
                    continue
                target = target.split('#', 1)[0]
                resolved = (document.parent / target).resolve()
                with self.subTest(document=str(document.relative_to(ROOT)), link=target):
                    self.assertTrue(resolved.is_relative_to(ROOT))
                    self.assertTrue(resolved.is_file(), target)


if __name__ == '__main__':
    unittest.main()
