#!/usr/bin/env python3
"""Offline safety tests for the selective installer (no Rime user directory used)."""
import importlib.util
import re
from pathlib import Path
import tempfile
import unittest

SCRIPT = Path(__file__).with_name('install-rime.py')
spec = importlib.util.spec_from_file_location('install_rime', SCRIPT)
installer = importlib.util.module_from_spec(spec)
spec.loader.exec_module(installer)


class SelectiveInstallerTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tracked = installer.tracked_files()

    def test_profiles_only_expose_selected_schemas(self):
        expected = {
            'chinese': {'sbzr.schema.yaml', 'sbzz.schema.yaml', 'easy_en.schema.yaml'},
            'english': {'easy_en.schema.yaml'},
            'japanese': {'jaroomaji.schema.yaml', 'easy_en.schema.yaml'},
            'all': {'sbzr.schema.yaml', 'sbzz.schema.yaml', 'easy_en.schema.yaml', 'jaroomaji.schema.yaml'},
        }
        for profile, schemas in expected.items():
            with self.subTest(profile=profile):
                bundle, runtime = installer.collect_bundle(installer.LANGUAGES[profile], self.tracked)
                found = {str(p) for p in bundle if str(p).endswith('.schema.yaml')}
                self.assertEqual(found, schemas)
                self.assertEqual(runtime, profile != 'english')
                self.assertNotIn('default.custom.yaml', {str(p) for p in bundle})
                dictionaries = (str(p).lower() for p in bundle if str(p).endswith('.dict.yaml'))
                self.assertFalse(any(any(name in path for name in ('userdb', 'shortcut', 'sync/', 'zdy.dict')) for path in dictionaries))

    def test_default_menu_and_full_installer_agree(self):
        default = installer.source_bytes('default.custom.yaml', self.tracked).decode()
        ids = re.findall(r'^    - schema: (\w+)$', default, re.M)
        self.assertEqual(ids, ['sbzr', 'sbzz', 'easy_en', 'jaroomaji'])
        self.assertEqual(ids, installer.LANGUAGES['all'])
        self.assertIn('var/previously_selected_schema: sbzr', default)

    def test_sbzz_bundle_contains_dictionary_and_lua_dependencies(self):
        bundle, runtime = installer.collect_bundle(['sbzz'], self.tracked)
        self.assertTrue(runtime)
        required = ['sbzz.base.dict.yaml', 'sbzz.fixed.txt', 'sbxlm.yaml', 'sbfh.yaml', 'lua/lib.lua', 'lua/sbxlm/core.lua',
                    'lua/sbxlm/ascii_composer.lua', 'lua/sbxlm/popping.lua']
        for path in required:
            self.assertIn(Path(path), bundle)
        self.assertNotIn(b'select: sbzr', bundle[Path('sbzz.schema.yaml')])

    def test_unselected_schema_shortcuts_are_removed_from_staged_schema_only(self):
        bundle, _ = installer.collect_bundle(['jaroomaji'], self.tracked)
        standalone = bundle[Path('jaroomaji.custom.yaml')].decode()
        schema = bundle[Path('jaroomaji.schema.yaml')].decode()
        self.assertNotIn('select: sbzr', standalone)
        self.assertNotIn('select: sbzr', schema)
        self.assertTrue((self.tracked and 'select: sbzr' in installer.source_bytes('jaroomaji.custom.yaml', self.tracked).decode()))
        combo, _ = installer.collect_bundle(installer.LANGUAGES['all'], self.tracked)
        self.assertIn('select: sbzr', combo[Path('jaroomaji.custom.yaml')].decode())

    def test_lua_registration_merge_adds_without_replacing_existing_entries(self):
        current = b'ascii_learning = require("ascii_learning")\nmy_product = require("my_product")\n'
        requested = b'ascii_learning = require("ascii_learning")\nshift_ascii_translator = require("shift_ascii_translator")\n'
        merged = installer.merge_lua_registrations(current, requested)
        self.assertIn(b'my_product = require("my_product")', merged)
        self.assertIn(b'shift_ascii_translator = require("shift_ascii_translator")', merged)
        self.assertEqual(installer.merge_lua_registrations(merged, requested), merged)
        with self.assertRaises(ValueError):
            installer.merge_lua_registrations(b'shift_ascii_translator = require("other")\n', requested)

    def test_schema_list_merge_preserves_existing_settings_and_is_idempotent(self):
        original = ('patch:\n  schema_list:\n    - schema: another_ime\n'
                    '  menu/page_size: 9\n  key_binder:\n    bindings: []\n')
        merged = installer.merge_schema_list(original, ['jaroomaji'])
        self.assertIn('    - schema: another_ime\n', merged)
        self.assertIn('    - schema: jaroomaji\n', merged)
        self.assertIn('  menu/page_size: 9\n  key_binder:\n    bindings: []\n', merged)
        self.assertEqual(installer.merge_schema_list(merged, ['jaroomaji']), merged)
        with self.assertRaises(ValueError):
            installer.merge_schema_list('patch:\n  schema_list: [pinyin]\n', ['jaroomaji'])

    def test_dry_run_leaves_existing_config_and_user_data_untouched(self):
        with tempfile.TemporaryDirectory(prefix='triweave-installer-test-') as temp:
            target = Path(temp) / 'rime'
            target.mkdir()
            custom = target / 'default.custom.yaml'
            custom.write_text('patch:\n  schema_list:\n    - schema: pinyin\n  menu/page_size: 9\n')
            database = target / 'pinyin.userdb.kct'
            database.write_bytes(b'opaque fixture; installer must leave this byte-identical')
            before = {p.name: p.read_bytes() for p in target.iterdir()}
            planned = installer.collect_bundle(['jaroomaji'], self.tracked)[0]
            result = installer.append_schema_ids(custom.read_text(), ['jaroomaji'])
            self.assertIn('    - schema: pinyin\n', result)
            self.assertIn('    - schema: jaroomaji\n', result)
            self.assertIn(database, target.iterdir())
            self.assertEqual(before, {p.name: p.read_bytes() for p in target.iterdir()})
            self.assertIn(Path('jaroomaji.schema.yaml'), planned)
            self.assertFalse(any('userdb' in str(path) for path in planned))

    def test_existing_different_schema_is_a_hard_conflict(self):
        with tempfile.TemporaryDirectory(prefix='triweave-installer-conflict-') as temp:
            target = Path(temp)
            schema = target / 'jaroomaji.schema.yaml'
            schema.write_text('# another Japanese IME schema\n')
            bundle, _ = installer.collect_bundle(['jaroomaji'], self.tracked)
            with self.assertRaises(ValueError):
                installer.preflight(target, bundle, set())
            self.assertEqual(schema.read_text(), '# another Japanese IME schema\n')

    def test_symlinked_schema_path_is_never_followed(self):
        with tempfile.TemporaryDirectory(prefix='triweave-installer-link-') as temp:
            root = Path(temp); target = root / 'rime'; outside = root / 'outside'
            target.mkdir(); outside.mkdir()
            sentinel = outside / 'jaroomaji.schema.yaml'; sentinel.write_text('keep me\n')
            (target / 'jaroomaji.schema.yaml').symlink_to(sentinel)
            bundle, _ = installer.collect_bundle(['jaroomaji'], self.tracked)
            with self.assertRaises(ValueError):
                installer.preflight(target, bundle, set())
            self.assertEqual(sentinel.read_text(), 'keep me\n')


if __name__ == '__main__':
    unittest.main(verbosity=2)
