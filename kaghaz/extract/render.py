"""Turn an uploaded PDF or photo into page images for the vision model.

Everything stays in memory: pages are never written to disk. Errors are fixed
strings raised `from None`, because the underlying messages and causes can carry
file names or file content.
"""

import io
import logging
import threading

import pypdfium2 as pdfium
import pypdfium2.raw as pdfium_raw
from PIL import Image, ImageOps

logger = logging.getLogger(__name__)

# Long side of any image sent to the model. The API downsizes anything larger
# anyway, so bigger pages only cost upload time and memory.
MAX_SIDE = 2000
# A photo of this many pixels or more is refused before it is decoded
# (decompression bomb: a tiny file that expands to gigabytes).
_MAX_PIXELS = 100_000_000
# pdfium is not thread-safe, and the API may call us from a thread pool.
_PDFIUM_LOCK = threading.Lock()


class RenderError(Exception):
    """The upload could not be turned into page images."""


class RenderedPages(list[bytes]):
    """PNG bytes, one per page, in order.

    `skipped` is how many pages after `max_pages` were left out, so the caller
    can tell the user instead of dropping them silently.
    """

    skipped: int = 0


def _png(image: Image.Image) -> bytes:
    out = io.BytesIO()
    image.convert("RGB").save(out, "PNG")
    return out.getvalue()


def downscale(image: Image.Image, max_side: int = MAX_SIDE) -> Image.Image:
    """Shrink so the long side is at most `max_side`; never enlarges."""
    longest = max(image.size)
    if longest <= max_side:
        return image
    ratio = max_side / longest
    size = (max(1, round(image.width * ratio)), max(1, round(image.height * ratio)))
    return image.resize(size, Image.Resampling.LANCZOS)


def normalize_image(content: bytes) -> bytes:
    """A JPEG or PNG upload as a bounded RGB PNG (EXIF rotation applied)."""
    try:
        with Image.open(io.BytesIO(content)) as image:
            if image.format not in ("JPEG", "PNG"):
                raise RenderError("the image is not a JPEG or PNG")
            if image.width * image.height >= _MAX_PIXELS:
                raise RenderError("the image is too large")
            # Phone photos are often stored sideways with an EXIF flag; unrotated
            # pages would be read sideways.
            upright = ImageOps.exif_transpose(image)
            return _png(downscale(upright))
    except RenderError:
        raise
    except Image.DecompressionBombError:
        # Pillow's own guard fires inside Image.open for the very largest images.
        raise RenderError("the image is too large") from None
    except Exception:
        raise RenderError("the file is not a readable image") from None


def render_pdf(content: bytes, *, max_pages: int = 4, dpi: int = 150) -> RenderedPages:
    """Render the first `max_pages` pages as PNGs; the rest are counted in `skipped`."""
    with _PDFIUM_LOCK:
        try:
            document = pdfium.PdfDocument(content)
        except pdfium.PdfiumError as error:
            if error.err_code == pdfium_raw.FPDF_ERR_PASSWORD:
                raise RenderError("the PDF is password protected") from None
            raise RenderError("the file is not a readable PDF") from None
        except Exception:
            raise RenderError("the file is not a readable PDF") from None

        try:
            total = len(document)
            if total == 0:
                raise RenderError("the PDF has no pages")
            pages = RenderedPages()
            for index in range(min(total, max_pages)):
                page = document[index]
                width, height = page.get_size()
                if not (width > 0 and height > 0):
                    raise RenderError("the PDF has an invalid page size")
                # Cap the scale up front: a page declared as 14,400 pt wide
                # would otherwise be rendered at gigapixel size first.
                scale = min(dpi / 72, MAX_SIDE / max(width, height))
                pages.append(_png(page.render(scale=scale).to_pil()))
            pages.skipped = total - len(pages)
        except RenderError:
            raise
        except Exception:
            raise RenderError("the PDF could not be rendered") from None
        finally:
            document.close()

    if pages.skipped:
        # A count only, never content.
        logger.warning("PDF has %d pages beyond the %d read", pages.skipped, max_pages)
    return pages
