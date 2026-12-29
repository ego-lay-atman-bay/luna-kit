"""Round trip tests for the ARK write settings."""
import hashlib
import io
import itertools
from pathlib import Path
import tempfile
import unittest
from unittest import mock

from luna_kit.ark import ARK

FILES = {
    'plain.txt': (b'abc' * 500, False, False),
    'packed.txt': (b'hello ' * 500, True, False),
    'dir/secret.txt': (b'secret ' * 500, True, True),
    'dir/raw_secret.bin': (bytes(range(256)) * 3 + b'xyz', False, True),
}
# game versions covering every ark version and both AES methods
VERSIONS = ['2.0.0a', '3.5.0a', '9.0.0a', '10.5.0a', '11.4.0m', '11.6.0o']


def build(path, game_version):
    with ARK(path, 'w') as ark:
        ark.set_game_version(game_version)
        for name, (data, compressed, encrypted) in FILES.items():
            with ark.open(name, 'w') as file:
                file.write(data)
                file.compressed = compressed
                file.encrypted = encrypted


class WriteSettingsTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.path = Path(self.tmp.name, '000_test.ark')

    def check(self, ark_version):
        with ARK(self.path) as ark:
            self.assertEqual(ark.ark_version, ark_version)
            for name, (data, _, encrypted) in FILES.items():
                self.assertEqual(ark.read(name), data, name)
                info = ark.getinfo(name)
                self.assertEqual(info.encrypted or info.aes_encrypted, encrypted)
                if info.aes_encrypted:
                    self.assertEqual(info.aes_iv, hashlib.md5(Path(name).name.encode()).digest())
            if ark_version >= 3:
                self.assertEqual(ark.metadata_iv, hashlib.md5(b'000_test').digest())

    def test_every_conversion(self):
        for source, dest in itertools.product(VERSIONS, repeat=2):
            with self.subTest(source=source, dest=dest):
                build(self.path, source)
                with ARK(self.path, 'a') as ark:
                    ark.set_game_version(dest)
                    expected = ark.write_ark_version
                self.check(expected)

    def test_new_archive_uses_derived_latest_key(self):
        with ARK(self.path, 'w') as ark:
            ark.write(__file__, 'a.py', encrypted=True)
        with ARK(self.path) as ark:
            self.assertTrue(ark.derived_aes_key)
            self.assertEqual(ark.aes_key, ARK.AES_KEYS['11.6.0o'])

    def test_custom_key_and_iv(self):
        for derived in (True, False):
            build(self.path, '11.6.0o')
            with ARK(self.path, 'a') as ark:
                ark.set_aes_key(b'k' * 32, derived=derived)
                ark.set_metadata_iv(b'i' * 16)
            with ARK(self.path, aes_key=b'k' * 32) as ark:
                self.assertEqual(ark.metadata_iv, b'i' * 16)
                for name, (data, *_) in FILES.items():
                    self.assertEqual(ark.read(name), data)
                self.assertEqual(ark.derived_aes_key, derived)

    def test_unchanged_settings_copy_without_recompressing(self):
        build(self.path, '11.6.0o')
        with mock.patch.object(ARK, '_write_payload', side_effect=AssertionError):
            with ARK(self.path, 'a') as ark:
                ark.remove('plain.txt')

    def test_external_metadata_keeps_direct_key(self):
        key = b'k' * 32
        build(self.path, '11.4.0m')
        with ARK(self.path, 'a') as ark:
            ark.set_aes_key(key, derived=False)
        with ARK(self.path, aes_key=key) as ark:
            raw = b''.join(m.pack(5) for m in ark.metadata_list())
        with ARK(self.path, 'a', aes_key=key, metadata_file=raw) as ark:
            ark.remove('plain.txt')
        with ARK(self.path, aes_key=key) as ark:
            self.assertFalse(ark.derived_aes_key)
            self.assertEqual(ark.read('dir/secret.txt'), FILES['dir/secret.txt'][0])

    def test_no_filename_gets_random_iv(self):
        ivs = set()
        for _ in range(2):
            buffer = io.BytesIO()
            ark = ARK(buffer, 'w')
            with ark.open('a', 'w') as file:
                file.write(b'x' * 100)
            ark.save()
            ivs.add(ark.metadata_iv)
        self.assertEqual(len(ivs), 2)

    def test_newer_version_checks_remote_keys(self):
        with mock.patch.object(ARK, '_fetch_remote_keys', return_value={'12.0.0o': b'n' * 32}):
            with ARK(self.path, 'w') as ark:
                ark.set_game_version('12.1.0o')
                self.assertEqual(ark.write_aes_key, b'n' * 32)

    def test_readonly(self):
        build(self.path, '11.6.0o')
        with ARK(self.path) as ark:
            with self.assertRaises(ValueError):
                ark.set_ark_version(4)
            with self.assertRaises(AttributeError):
                ark.aes_key = b'x' * 32


if __name__ == '__main__':
    unittest.main()
