# Credit goes to someone who wishes to remain anonymous
"""
Standalone utility to recover the ARK AES key from a `libMyPonyWorld.so` file.

The game never stores the AES key directly. It derives it at runtime with a
tiny helper (`ARK_DeriveKey`) from obfuscated bytes in the binary's .rodata:

- Pre-11.6.0o: XORs two 32-byte blobs sitting 0x20 (32) bytes apart:

      for i in range(32):
          key[i] = blob_A[i] ^ blob_B[i]     # blob_B == blob_A + 0x20

- 11.6.0o+: XORs each 4-byte group of a 128-byte table (producing the 32-byte
  master key used with HMAC-SHA256 to derive index and per-file AES keys):

      for i in range(32):
          key[i] = table[4*i] ^ table[4*i+1] ^ table[4*i+2] ^ table[4*i+3]

This script locates `ARK_DeriveKey` by its instruction pattern, decodes the
ADRP/ADD address reference(s) to the .rodata key material, and recovers the
32-byte key (with a .rodata marker fallback).

Usage:
    python find_ark_key.py path/to/libMyPonyWorld.so [another.so ...]
"""

from pathlib import Path
import struct
import sys
import zipfile

from .file_utils import PathOrBinaryFile, open_binary

# Pre-11.6.0o: trailing 36 bytes of `ARK_DeriveKey` (2-blob 32-byte XOR).
# Starts right after the two ADRP/ADD address-loading pairs (20 bytes):
#
#   B      loc
#   LDRB   W11, [X9, X8]
#   LDRB   W12, [X10, X8]
#   EOR    W11, W12, W11
#   STRB   W11, [X0, X8]
#   ADD    X8, X8, #1
#   CMP    X8, #0x20
#   B.NE   loc
#   RET
_SIGNATURE = bytes.fromhex(
    '06 00 00 14'
    '2b 69 68 38'
    '4c 69 68 38'
    '8b 01 0b 4a'
    '0b 68 28 38'
    '08 05 00 91'
    '1f 81 00 f1'
    '41 ff ff 54'
    'c0 03 5f d6'
)

# 11.6.0o+: trailing 52 bytes of `ARK_DeriveKey` (4-way XOR over 128-byte table).
# Starts right after the ADRP / MOV X8, XZR / ADD prologue (12 bytes), where
# X9 is initialized to `&table[3]`:
#
#   B      loc
#   LDURB  W10, [X9, #-3]
#   LDURB  W11, [X9, #-2]
#   LDURB  W12, [X9, #-1]
#   LDRB   W13, [X9], #4
#   EOR    W10, W11, W10
#   EOR    W10, W10, W12
#   EOR    W10, W10, W13
#   STRB   W10, [X0, X8]
#   ADD    X8, X8, #1
#   CMP    X8, #0x20
#   B.NE   loc
#   RET
_SIGNATURE_4WAY = bytes.fromhex(
    '0a 00 00 14'
    '2a d1 5f 38'
    '2b e1 5f 38'
    '2c f1 5f 38'
    '2d 45 40 38'
    '6a 01 0a 4a'
    '4a 01 0c 4a'
    '4a 01 0d 4a'
    '0a 68 28 38'
    '08 05 00 91'
    '1f 81 00 f1'
    'c1 fe ff 54'
    'c0 03 5f d6'
)

_KEY_LENGTH = 32

# The "deadbeaf" marker (0x00FABCDE, 0xDEADBEAF, 0xBEAFDEAD, 0x12141412) that
# appears in .rodata around the XXTEA key and AES key material. Used as a
# secondary landmark to locate the key:
#
# Pre-11.6.0o:
#   [marker 16][XXTEA key 16][marker 16][blob B 32][blob A 32]
#
# 11.6.0o+:
#   [marker 16][4-way XOR table 128][XXTEA blob 1 16][XXTEA blob 2 16]["\x00ark-index\x00"]
_MARKER = bytes.fromhex(
    'de bc fa 00'
    'af be ad de'
    'ad de af be'
    '12 14 14 12'
)

# The XXTEA key (stored in plaintext pre-11.6.0o, or XOR-split into two 16-byte
# blobs in 11.6.0o+).
_XXTEA_KEY = bytes.fromhex('34 2a 5b 3d 10 ff 3f 92 a4 46 e3 00 2b 90 74 0c')

# Label appended to the archive IV when deriving the ARK v5 index key; sits
# immediately after the XOR-split XXTEA key blobs in 11.6.0o+ .rodata.
_ARK_INDEX_LABEL = b'\x00ark-index\x00'


def _sign_extend(value, bits):
    sign = 1 << (bits - 1)
    return value - (1 << bits) if value & sign else value


def _decode_adrp(insn, pc):
    """Return the page address targeted by an AArch64 ADRP instruction."""
    immlo = (insn >> 29) & 0x3
    immhi = (insn >> 5) & 0x7FFFF
    imm = _sign_extend((immhi << 2) | immlo, 21)
    return (pc & ~0xFFF) + (imm << 12)


def _decode_add_imm(insn):
    """Return the 12-bit immediate of an AArch64 ADD Xd, Xn, #imm."""
    return (insn >> 10) & 0xFFF


def _load_segments(data):
    """Parse the 64-bit little-endian ELF PT_LOAD segments.

    Returns a list of (vaddr, offset, filesz) tuples.
    """
    if len(data) < 0x40 or data[:4] != b'\x7fELF':
        raise ValueError('not a valid ELF file')
    if data[4] != 2:
        raise ValueError('only 64-bit ELF files are supported')
    if data[5] != 1:
        raise ValueError('only little-endian ELF files are supported')

    e_phoff = struct.unpack_from('<Q', data, 0x20)[0]
    e_phentsize = struct.unpack_from('<H', data, 0x36)[0]
    e_phnum = struct.unpack_from('<H', data, 0x38)[0]

    segments = []
    for i in range(e_phnum):
        off = e_phoff + i * e_phentsize
        p_type = struct.unpack_from('<I', data, off)[0]
        if p_type != 1:  # PT_LOAD
            continue
        p_offset = struct.unpack_from('<Q', data, off + 0x8)[0]
        p_vaddr = struct.unpack_from('<Q', data, off + 0x10)[0]
        p_filesz = struct.unpack_from('<Q', data, off + 0x20)[0]
        segments.append((p_vaddr, p_offset, p_filesz))

    return segments


def _offset_to_va(offset, segments):
    for vaddr, foffset, filesz in segments:
        if foffset <= offset < foffset + filesz:
            return vaddr + (offset - foffset)
    raise ValueError(f'file offset 0x{offset} is not within a loadable segment')


def _va_to_offset(va, segments):
    for vaddr, foffset, filesz in segments:
        if vaddr <= va < vaddr + filesz:
            return foffset + (va - vaddr)
    raise ValueError(f'virtual address 0x{va} is not within a loadable segment')

def _xor(a, b):
    return bytes(x ^ y for x, y in zip(a, b))


def _xor4(table):
    return bytes(
        table[i] ^ table[i + 1] ^ table[i + 2] ^ table[i + 3]
        for i in range(0, len(table), 4)
    )


def _find_by_signature_4way(data, segments):
    """Locate 11.6.0o+ ARK_DeriveKey (4-way XOR over a 128-byte table)."""
    start = 0
    while True:
        match = data.find(_SIGNATURE_4WAY, start)
        if match == -1:
            break
        start = match + 1

        func_off = match - 12
        if func_off < 0:
            continue

        try:
            func_va = _offset_to_va(func_off, segments)
        except ValueError:
            continue

        prolog = struct.unpack_from('<3I', data, func_off)
        adrp_idx = add_idx = mov_idx = None
        for i, insn in enumerate(prolog):
            if (insn & 0x9F000000) == 0x90000000:      # ADRP Xd, page
                adrp_idx = i
            elif (insn & 0xFFC00000) == 0x91000000:    # ADD Xd, Xn, #imm
                add_idx = i
            elif (insn & 0xFFFFFFE0) == 0xAA1F03E0:    # MOV Xd, XZR
                mov_idx = i

        if adrp_idx is None or add_idx is None or mov_idx is None or adrp_idx > add_idx:
            continue

        adrp_insn = prolog[adrp_idx]
        add_insn = prolog[add_idx]
        if ((add_insn >> 5) & 0x1F) != (adrp_insn & 0x1F):
            continue

        # X9 is initialized to `&table[3]` for the LDURB #-3/#-2/#-1 + LDRB #4 loop.
        addr_plus_3 = _decode_adrp(adrp_insn, func_va + adrp_idx * 4) + _decode_add_imm(add_insn)
        table_va = addr_plus_3 - 3

        try:
            table_off = _va_to_offset(table_va, segments)
        except ValueError:
            continue

        table = data[table_off : table_off + _KEY_LENGTH * 4]
        if len(table) != _KEY_LENGTH * 4:
            continue

        return _xor4(table)

    return None


def _find_by_signature_2way(data, segments):
    """Locate pre-11.6.0o ARK_DeriveKey (XOR of two 32-byte blobs)."""
    start = 0
    while True:
        match = data.find(_SIGNATURE, start)
        if match == -1:
            break
        start = match + 1

        func_off = match - 20
        if func_off < 0:
            continue

        try:
            func_va = _offset_to_va(func_off, segments)
        except ValueError:
            continue

        adrp_b, adrp_a, mov, add_b, add_a = struct.unpack_from('<5I', data, func_off)

        # Validate the surrounding instructions so we only accept real matches.
        if (adrp_b & 0x9F000000) != 0x90000000:  # ADRP
            continue
        if (adrp_a & 0x9F000000) != 0x90000000:  # ADRP
            continue
        if (mov & 0xFFFFFFE0) != 0xAA1F03E0:     # MOV Xn, XZR
            continue
        if (add_b & 0xFFC00000) != 0x91000000:   # ADD Xn, Xn, #imm
            continue
        if (add_a & 0xFFC00000) != 0x91000000:   # ADD Xn, Xn, #imm
            continue

        addr_b = _decode_adrp(adrp_b, func_va) + _decode_add_imm(add_b)
        addr_a = _decode_adrp(adrp_a, func_va + 4) + _decode_add_imm(add_a)

        try:
            off_b = _va_to_offset(addr_b, segments)
            off_a = _va_to_offset(addr_a, segments)
        except ValueError:
            continue

        blob_b = data[off_b:off_b + _KEY_LENGTH]
        blob_a = data[off_a:off_a + _KEY_LENGTH]

        if len(blob_a) != _KEY_LENGTH or len(blob_b) != _KEY_LENGTH:
            continue

        return _xor(blob_a, blob_b)

    return None


def _find_by_signature(data):
    """Primary method: locate ARK_DeriveKey by its instruction signature."""
    segments = _load_segments(data)

    for finder in (_find_by_signature_4way, _find_by_signature_2way):
        key = finder(data, segments)
        if key is not None:
            return key

    raise ValueError('could not locate ARK_DeriveKey in the binary')


def _find_by_marker(data):
    """Secondary method: locate the key via the deadbeaf marker + XXTEA key.

    Supports both .rodata layouts across game versions even if ARK_DeriveKey's
    code changes (or on non-arm64 architectures):

    11.6.0o+:
        offset  0x00:  marker (16 bytes)
        offset +0x10:  4-way XOR master key table (128 bytes)
        offset +0x90:  XXTEA key blob 1 (16 bytes)
        offset +0xa0:  XXTEA key blob 2 (16 bytes)  (blob 1 ^ blob 2 == XXTEA key)
        offset +0xb0:  "\\x00ark-index\\x00"

    Pre-11.6.0o (relative to the plaintext XXTEA key):
        offset -0x10:  marker (16 bytes)   (optional padding before it)
        offset  0x00:  XXTEA key (16 bytes)
        offset +0x10:  marker (16 bytes)
        offset +0x20:  blob B (32 bytes)
        offset +0x40:  blob A (32 bytes)
    """
    # 11.6.0o+ layout via deadbeaf marker + XOR-split XXTEA key.
    start = 0
    while True:
        idx = data.find(_MARKER, start)
        if idx == -1:
            break
        start = idx + 1

        xxtea_a = data[idx + 0x90 : idx + 0xa0]
        xxtea_b = data[idx + 0xa0 : idx + 0xb0]
        if len(xxtea_b) != len(_XXTEA_KEY) or _xor(xxtea_a, xxtea_b) != _XXTEA_KEY:
            continue

        table = data[idx + 0x10 : idx + 0x90]
        if len(table) != _KEY_LENGTH * 4:
            continue

        return _xor4(table)

    # 11.6.0o+ fallback via "\x00ark-index\x00" + XOR-split XXTEA key.
    start = 0
    while True:
        idx = data.find(_ARK_INDEX_LABEL, start)
        if idx == -1:
            break
        start = idx + 1

        if idx < 0xa0:
            continue

        xxtea_a = data[idx - 0x20 : idx - 0x10]
        xxtea_b = data[idx - 0x10 : idx]
        if _xor(xxtea_a, xxtea_b) != _XXTEA_KEY:
            continue

        table = data[idx - 0xa0 : idx - 0x20]
        return _xor4(table)

    # Pre-11.6.0o layout via plaintext XXTEA key + deadbeaf marker.
    start = 0
    while True:
        idx = data.find(_XXTEA_KEY, start)
        if idx == -1:
            break
        start = idx + 1

        # The marker must sit 16 bytes after the XXTEA key, right before blob B.
        if data[idx + 0x10 : idx + 0x20] != _MARKER:
            continue

        blob_b = data[idx + 0x20 : idx + 0x40]
        blob_a = data[idx + 0x40 : idx + 0x60]

        if len(blob_a) != _KEY_LENGTH or len(blob_b) != _KEY_LENGTH:
            continue

        return _xor(blob_a, blob_b)

    raise ValueError('could not locate the AES key via the deadbeaf marker')


def find_aes_key(file: PathOrBinaryFile):
    """Recover the ARK AES key from the raw bytes of libMyPonyWorld.so.

    Tries the primary method (ARK_DeriveKey signature) first, then falls back
    to the secondary method (deadbeaf marker + XXTEA key landmark).
    """

    ARCHITECTURES = [
        "arm64-v8a",
        "armeabi-v7a",
        "x86",
        "x86_64",
    ]

    data = b''
        
    with open_binary(file, 'r') as filein:
        if filein.read(4) == b'PK\x03\x04':
            filein.seek(0)
            with zipfile.ZipFile(filein) as zip:
                lib_info: zipfile.ZipInfo | None = None
                
                for arch in ARCHITECTURES:
                    try:
                        lib_info = zip.getinfo(f'lib/{arch}/libMyPonyWorld.so')
                        break
                    except KeyError:
                        continue
                
                if lib_info is None:
                    raise FileNotFoundError('Cannot find libMyPonyWorld.so, probably not a lib apk')
                
                data = zip.read(lib_info)
        else:
            filein.seek(0)
            data = filein.read()

    
    errors = []

    for finder in (_find_by_signature, _find_by_marker):
        try:
            return finder(data)
        except ValueError as e:
            errors.append(str(e))

    raise ValueError('; '.join(errors))


def main(argv):
    if len(argv) < 2:
        if __doc__:
            sys.stderr.write(__doc__)
        return 1

    label = len(argv) > 2
    failed = False
    for path in argv[1:]:
        try:
            key = find_aes_key(Path(path).read_bytes())
        except Exception as e:
            sys.stderr.write(f'{path}: error: {e}\n')
            failed = True
            continue
        if label:
            print(f'{path}: {key.hex()}')
        else:
            print(key.hex())

    return 1 if failed else 0


if __name__ == '__main__':
    sys.exit(main(sys.argv))
