"""Validate the shipped PNG files without adding runtime dependencies."""
from pathlib import Path
import struct
import unittest
import zlib

BRAND = (Path(__file__).parents[1] / 'custom_components'
         / 'dodena_cleaning_manager' / 'brand')


def png_dimensions(path):
    """Check PNG framing, chunk CRCs and the presence of image data."""
    data = path.read_bytes()
    if data[:8] != b'\x89PNG\r\n\x1a\n':
        raise ValueError(f'Invalid PNG signature: {path.name}')
    offset = 8
    chunks = []
    dimensions = None
    while offset < len(data):
        length, kind = struct.unpack_from('>I4s', data, offset)
        end = offset + 8 + length
        payload = data[offset + 8:end]
        expected, = struct.unpack_from('>I', data, end)
        if zlib.crc32(kind + payload) != expected:
            raise ValueError(f'Invalid PNG checksum: {path.name}')
        if kind == b'IHDR':
            dimensions = struct.unpack_from('>II', payload)
        chunks.append(kind)
        offset = end + 4
        if kind == b'IEND':
            break
    if (offset != len(data) or chunks[0] != b'IHDR'
            or chunks[-1] != b'IEND' or b'IDAT' not in chunks):
        raise ValueError(f'Incomplete PNG: {path.name}')
    return dimensions


class BrandingTests(unittest.TestCase):
    def test_exact_supported_filenames(self):
        self.assertEqual({p.name for p in BRAND.iterdir()}, {
            'icon.png', 'icon@2x.png', 'logo.png', 'logo@2x.png',
            'dark_logo.png', 'dark_logo@2x.png'})

    def test_square_icons(self):
        self.assertEqual(png_dimensions(BRAND / 'icon.png'), (256, 256))
        self.assertEqual(png_dimensions(BRAND / 'icon@2x.png'), (512, 512))

    def test_landscape_wordmark_and_dark_variants(self):
        for suffix, height in (('', 128), ('@2x', 256)):
            light = png_dimensions(BRAND / f'logo{suffix}.png')
            dark = png_dimensions(BRAND / f'dark_logo{suffix}.png')
            self.assertEqual(light, dark)
            self.assertEqual(light[1], height)
            self.assertGreater(light[0], height)
        self.assertNotEqual((BRAND / 'logo.png').read_bytes(),
                            (BRAND / 'dark_logo.png').read_bytes())
