import base64
import struct
import zlib

# Valid 1x1 minimal JPEG
_TINY_JPG_B64 = (
    "/9j/4AAQSkZJRgABAQEASABIAAD/2wBDAP//////////////////////////////////////////"
    "////////////wgALCAABAAEBAREA/8QAFBABAAAAAAAAAAAAAAAAAAAAAP/aAAgBAQABPxA="
)


def make_png(size_bytes: int = 0) -> bytes:
    """Create a valid minimal 1x1 PNG image, optionally padded with trailing bytes (still valid PNG for MIME/getimagesize)."""
    def chunk(tag: bytes, data: bytes) -> bytes:
        return struct.pack(">I", len(data)) + tag + data + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)

    ihdr = struct.pack(">IIBBBBB", 1, 1, 8, 2, 0, 0, 0)
    raw_scanline = b"\x00\xff\x00\x00"
    idat = zlib.compress(raw_scanline)
    png = b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr) + chunk(b"IDAT", idat) + chunk(b"IEND", b"")
    if size_bytes > len(png):
        png += b"\x00" * (size_bytes - len(png))
    return png


def make_jpg() -> bytes:
    return base64.b64decode(_TINY_JPG_B64)


def make_pdf(size_bytes: int = 0) -> bytes:
    """Create a valid minimal PDF 1.4 document, optionally padded after %%EOF."""
    pdf = (
        b"%PDF-1.4\n"
        b"1 0 obj\n<< /Type /Catalog /Pages 2 0 R >>\nendobj\n"
        b"2 0 obj\n<< /Type /Pages /Kids [3 0 R] /Count 1 >>\nendobj\n"
        b"3 0 obj\n<< /Type /Page /Parent 2 0 R /MediaBox [0 0 200 200] >>\nendobj\n"
        b"xref\n0 4\n0000000000 65535 f \n0000000009 00000 n \n0000000058 00000 n \n0000000115 00000 n \n"
        b"trailer\n<< /Size 4 /Root 1 0 R >>\nstartxref\n190\n%%EOF\n"
    )
    if size_bytes > len(pdf):
        pdf += b"% " + b"0" * (size_bytes - len(pdf) - 2)
    return pdf


def make_exe_bytes() -> bytes:
    """MZ PE stub header so magic bytes identify as Windows/DOS executable."""
    return b"MZ\x90\x00\x03\x00\x00\x00\x04\x00\x00\x00\xff\xff\x00\x00\xb8\x00\x00\x00" + b"\x00" * 64
