"""Tests for reading already-decrypted external metadata binary files in ARK."""
import hashlib
import io
from pathlib import Path
import tempfile
import unittest

import zstandard

from luna_kit.ark import ARK, ARKHeader, ARKMetadata, BadARKFile


def _build_synthetic_ark(
    files: dict[str, bytes],
    version: int = 5,
    *,
    corrupt_embedded_metadata: bool = True,
    zero_metadata_header: bool = False,
) -> tuple[bytes, bytes, bytes]:
    """Build a synthetic .ark file and return (ark_bytes, raw_metadata_bytes, zstd_metadata_bytes).

    If corrupt_embedded_metadata is True, the embedded metadata block is replaced with
    un-decryptable garbage so tests prove the external metadata file is actually used.
    """
    header = ARKHeader(
        file_count=len(files),
        version=version,
        metadata_offset=0,
        metadata_length=0,
        aes_metadata_iv=b'\x11' * 16 if version >= 3 else b'',
    )

    body = bytearray(b'\x00' * header.packed_size)
    metadata_entries: list[ARKMetadata] = []

    for full_path, content in files.items():
        compressed = zstandard.compress(content) if version >= 3 else content
        file_location = len(body)
        body.extend(compressed)

        path = Path(full_path)
        pathname = '' if str(path.parent) == '.' else path.parent.as_posix()
        metadata_entries.append(ARKMetadata(
            filename=path.name,
            pathname=pathname,
            file_location=file_location,
            original_filesize=len(content),
            compressed_size=len(compressed),
            encrypted_size=0,
            timestamp=1700000000,
            unknown1=0,
            unknown2=b'\x00' * 40 if version >= 4 else b'',
            md5sum=hashlib.md5(content).digest(),
            priority=0,
            aes_encrypted=False,
            aes_iv=b'\x00' * 16 if version == 5 else b'',
        ))

    raw_metadata = b''.join(entry.pack(version) for entry in metadata_entries)
    zstd_metadata = zstandard.compress(raw_metadata, 12)

    if zero_metadata_header:
        header.metadata_offset = 0
        header.metadata_length = 0
    else:
        header.metadata_offset = len(body)
        embedded = b'\xff' * 64 if corrupt_embedded_metadata else zstd_metadata
        header.metadata_length = len(embedded)
        body.extend(embedded)

    packed_header = header.pack()
    body[:len(packed_header)] = packed_header

    return bytes(body), raw_metadata, zstd_metadata


class ExternalMetadataTests(unittest.TestCase):
    def test_v5_ark_with_raw_uncompressed_metadata_bytes_and_file(self):
        expected = {
            'data_ver.xml': b'<Version Value="11.5.0"/>',
            'nested/hello.txt': b'Hello from external metadata!',
        }
        ark_bytes, raw_metadata, _ = _build_synthetic_ark(expected, version=5)

        # Bytes input
        with ARK(ark_bytes, metadata_file=raw_metadata) as ark:
            self.assertEqual(set(ark.namelist()), set(expected.keys()))
            for name, content in expected.items():
                self.assertEqual(ark.read(name), content)
                self.assertTrue(ark.validate(name))

        # File path (str and Path) and BinaryIO input
        with tempfile.TemporaryDirectory() as tmpdir:
            ark_path = Path(tmpdir) / 'test.ark'
            meta_path = Path(tmpdir) / 'metadata.bin'
            ark_path.write_bytes(ark_bytes)
            meta_path.write_bytes(raw_metadata)

            with ARK(str(ark_path), metadata_file=str(meta_path)) as ark:
                self.assertEqual(ark.read('nested/hello.txt'), expected['nested/hello.txt'])

            with ARK(ark_path, metadata_file=meta_path) as ark:
                self.assertEqual(ark.read('data_ver.xml'), expected['data_ver.xml'])

            meta_stream = io.BytesIO(raw_metadata)
            with ARK(ark_path, metadata_file=meta_stream) as ark:
                self.assertEqual(ark.read('data_ver.xml'), expected['data_ver.xml'])
            self.assertFalse(meta_stream.closed)

    def test_v5_ark_with_zstd_compressed_metadata(self):
        expected = {'config.json': b'{"ok": true}'}
        ark_bytes, _, zstd_metadata = _build_synthetic_ark(expected, version=5)

        with ARK(ark_bytes, metadata_file=zstd_metadata) as ark:
            self.assertEqual(ark.namelist(), ['config.json'])
            self.assertEqual(ark.read('config.json'), expected['config.json'])

    def test_v4_ark_with_external_metadata(self):
        expected = {'a.txt': b'alpha', 'dir/b.txt': b'beta'}
        ark_bytes, raw_metadata, zstd_metadata = _build_synthetic_ark(expected, version=4)

        for meta in (raw_metadata, zstd_metadata):
            with ARK(ark_bytes, metadata_file=meta) as ark:
                self.assertEqual(ark.read('a.txt'), b'alpha')
                self.assertEqual(ark.read('dir/b.txt'), b'beta')

    def test_external_metadata_ignores_zero_metadata_header_offsets(self):
        expected = {'only.bin': b'\x01\x02\x03\x04'}
        ark_bytes, raw_metadata, _ = _build_synthetic_ark(
            expected,
            version=5,
            zero_metadata_header=True,
        )

        with ARK(ark_bytes, metadata_file=raw_metadata) as ark:
            self.assertEqual(ark.read('only.bin'), b'\x01\x02\x03\x04')

    def test_mismatched_metadata_size_raises_bad_ark_file(self):
        ark_bytes, raw_metadata, _ = _build_synthetic_ark({'a.txt': b'123'}, version=5)

        with self.assertRaises(BadARKFile):
            ARK(ark_bytes, metadata_file=raw_metadata[:-4])

    def test_missing_metadata_file_path_raises_file_not_found(self):
        ark_bytes, _, _ = _build_synthetic_ark({'a.txt': b'123'}, version=5)

        with self.assertRaises(FileNotFoundError):
            ARK(ark_bytes, metadata_file='/nonexistent/path/to/metadata.bin')

    def test_cli_ark_and_dump_accept_metadata_flag(self):
        from argparse import ArgumentParser
        from luna_kit.cli.ark import ARKParser
        from luna_kit.cli.dump import DumpCommand

        expected = {'test.txt': b'cli metadata test'}
        ark_bytes, raw_metadata, _ = _build_synthetic_ark(expected, version=5)

        with tempfile.TemporaryDirectory() as tmpdir:
            ark_path = Path(tmpdir) / 'sample.ark'
            meta_path = Path(tmpdir) / 'sample.meta'
            out_dir = Path(tmpdir) / 'extracted'
            ark_path.write_bytes(ark_bytes)
            meta_path.write_bytes(raw_metadata)

            ark_parser = ArgumentParser()
            ARKParser.build_args(ark_parser)

            list_args = ark_parser.parse_args(['list', str(ark_path), '-m', str(meta_path)])
            self.assertEqual(list_args.metadata, str(meta_path))
            ARKParser.run_command(list_args)

            extract_args = ark_parser.parse_args([
                'extract', str(ark_path), '-m', str(meta_path), '-o', str(out_dir),
            ])
            self.assertEqual(extract_args.metadata, str(meta_path))
            ARKParser.run_command(extract_args)
            self.assertEqual((out_dir / 'test.txt').read_bytes(), expected['test.txt'])

            dump_parser = ArgumentParser()
            DumpCommand.build_args(dump_parser)
            dump_args = dump_parser.parse_args([str(ark_path), '--metadata', str(meta_path)])
            self.assertEqual(dump_args.metadata, str(meta_path))


if __name__ == '__main__':
    unittest.main()
