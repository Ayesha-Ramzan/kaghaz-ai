import io
import logging
import traceback

import pytest
from PIL import Image
from pdfs import bill_image, encrypted_pdf, image_bytes, make_pdf

from kaghaz.extract import RenderError
from kaghaz.extract.render import MAX_SIDE, normalize_image, render_pdf


def size_of(png: bytes):
    with Image.open(io.BytesIO(png)) as image:
        assert image.format == "PNG"
        return image.size


def test_pages_come_back_in_order_as_png():
    # Different page shapes so the order is observable.
    pages = render_pdf(make_pdf((200, 300), (300, 200), (200, 200)), dpi=72)
    assert [size_of(p) for p in pages] == [(200, 300), (300, 200), (200, 200)]
    assert pages.skipped == 0


def test_page_cap_reports_skipped_pages(caplog):
    caplog.set_level(logging.DEBUG)
    pages = render_pdf(make_pdf(*[(200, 200)] * 6), max_pages=4, dpi=72)
    assert len(pages) == 4
    assert pages.skipped == 2
    assert "2 pages" in caplog.text


def test_render_dpi_scales_the_page():
    pages = render_pdf(make_pdf((200, 100)), dpi=144)
    assert size_of(pages[0]) == (400, 200)


def test_large_pages_are_bounded_before_rendering():
    # Declared page size of ~14,000 pt: must never be rendered at full size.
    pages = render_pdf(make_pdf((14000, 7000)), dpi=150)
    assert max(size_of(pages[0])) == MAX_SIDE


@pytest.mark.parametrize(
    ("content", "reason"),
    [
        (b"", "not a readable PDF"),
        (b"just some text", "not a readable PDF"),
        (make_pdf((200, 200))[:150], "not a readable PDF"),
        (encrypted_pdf(), "password protected"),
    ],
)
def test_bad_pdfs_raise_one_typed_error(content, reason):
    with pytest.raises(RenderError, match=reason):
        render_pdf(content)


def test_pdf_without_pages_is_rejected():
    empty = (
        b"%PDF-1.4\n1 0 obj\n<< /Type /Catalog /Pages 2 0 R >>\nendobj\n"
        b"2 0 obj\n<< /Type /Pages /Kids [] /Count 0 >>\nendobj\n"
        b"trailer\n<< /Root 1 0 R /Size 3 >>\n%%EOF\n"
    )
    with pytest.raises(RenderError):
        render_pdf(empty)


def test_errors_carry_no_content():
    secret = b"SECRET-ACCOUNT-123"
    for content in (secret, make_pdf((200, 200))[:150] + secret, encrypted_pdf(secret)):
        with pytest.raises(RenderError) as caught:
            render_pdf(content)
        text = "".join(traceback.format_exception(caught.value))
        assert secret.decode() not in text
        assert caught.value.__cause__ is None


@pytest.mark.parametrize("fmt", ["PNG", "JPEG"])
def test_small_images_pass_through_as_png(fmt):
    assert size_of(normalize_image(image_bytes(fmt, (300, 200)))) == (300, 200)


def test_large_images_are_downscaled_keeping_the_ratio():
    out = normalize_image(image_bytes("PNG", (4000, 3000)))
    assert size_of(out) == (MAX_SIDE, 1500)


def test_exif_rotation_is_applied():
    # Orientation 6: stored landscape, meant to be shown portrait.
    out = normalize_image(image_bytes("JPEG", (300, 200), exif_orientation=6))
    assert size_of(out) == (200, 300)


@pytest.mark.parametrize("content", [b"", b"not an image", make_pdf((50, 50)), image_bytes("PNG")[:40]])
def test_unreadable_images_raise(content):
    with pytest.raises(RenderError):
        normalize_image(content)


def test_other_image_formats_are_rejected():
    out = io.BytesIO()
    bill_image((50, 50)).save(out, "GIF")
    with pytest.raises(RenderError):
        normalize_image(out.getvalue())


def test_decompression_bombs_are_refused_before_decoding():
    out = io.BytesIO()
    Image.new("1", (20000, 20000)).save(out, "PNG")  # tiny file, 400M pixels
    assert len(out.getvalue()) < 1_000_000
    with pytest.raises(RenderError, match="too large"):
        normalize_image(out.getvalue())
