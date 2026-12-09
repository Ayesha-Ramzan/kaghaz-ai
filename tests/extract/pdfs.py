"""Synthetic PDFs and images built in code. No real documents."""

import hashlib
import io
import struct

from PIL import Image, ImageDraw

_PAD = bytes.fromhex(
    "28BF4E5E4E758A4164004E56FFFA01082E2E00B6D0683E802F0CA9FE6453697A"
)


def bill_image(size=(1240, 1754), label="BILL"):
    image = Image.new("RGB", size, "white")
    ImageDraw.Draw(image).text((20, 20), label, fill="black")
    return image


def make_pdf(*sizes):
    """A PDF with one page per (width, height) image size."""
    pages = [bill_image(size, f"PAGE {n}") for n, size in enumerate(sizes, 1)]
    out = io.BytesIO()
    pages[0].save(out, "PDF", save_all=True, append_images=pages[1:])
    return out.getvalue()


def image_bytes(fmt, size=(300, 200), exif_orientation=None):
    out = io.BytesIO()
    options = {}
    if exif_orientation:
        exif = Image.Exif()
        exif[0x0112] = exif_orientation
        options["exif"] = exif
    bill_image(size).save(out, fmt, **options)
    return out.getvalue()


def _rc4(key, data):
    state = list(range(256))
    j = 0
    for i in range(256):
        j = (j + state[i] + key[i % len(key)]) % 256
        state[i], state[j] = state[j], state[i]
    i = j = 0
    out = bytearray()
    for byte in data:
        i = (i + 1) % 256
        j = (j + state[i]) % 256
        state[i], state[j] = state[j], state[i]
        out.append(byte ^ state[(state[i] + state[j]) % 256])
    return bytes(out)


def encrypted_pdf(user_password=b"secret"):
    """An empty one-page PDF locked with a user password (RC4 40-bit, R2).

    Pillow cannot write encrypted PDFs; pdfium only needs the Encrypt
    dictionary to tell that a password is required.
    """
    doc_id = b"0123456789abcdef"
    permissions = -4
    padded = (user_password + _PAD)[:32]
    owner_key = hashlib.md5((b"owner" + _PAD)[:32]).digest()[:5]
    owner = _rc4(owner_key, padded)
    key = hashlib.md5(padded + owner + struct.pack("<i", permissions) + doc_id).digest()[:5]
    user = _rc4(key, _PAD)

    def hex_(data):
        return b"<" + data.hex().encode() + b">"

    objects = [
        b"<< /Type /Catalog /Pages 2 0 R >>",
        b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
        b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 200 200] >>",
        b"<< /Filter /Standard /V 1 /R 2 /O " + hex_(owner) + b" /U " + hex_(user)
        + b" /P " + str(permissions).encode() + b" >>",
    ]
    body = b"%PDF-1.4\n"
    offsets = []
    for number, obj in enumerate(objects, 1):
        offsets.append(len(body))
        body += f"{number} 0 obj\n".encode() + obj + b"\nendobj\n"
    xref = len(body)
    body += f"xref\n0 {len(objects) + 1}\n".encode() + b"0000000000 65535 f \n"
    body += b"".join(f"{offset:010d} 00000 n \n".encode() for offset in offsets)
    body += (
        f"trailer\n<< /Size {len(objects) + 1} /Root 1 0 R /Encrypt 4 0 R /ID ["
        .encode() + hex_(doc_id) + hex_(doc_id) + f"] >>\nstartxref\n{xref}\n%%EOF\n".encode()
    )
    return body
