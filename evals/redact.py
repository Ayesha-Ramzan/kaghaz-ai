"""Remove personal data from a bill image before it can be committed.

    python -m evals.redact evals/raw/bill.jpg --manifest evals/raw/bill.boxes.json \\
        --out evals/data/lesco-001.png

Boxes are filled solid rather than blurred: blurred digits and short names can be
recovered by blurring guesses and comparing.
"""

import argparse
import hashlib
import json
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageOps

from evals.labels import DATA_DIRS, sidecar_path

CATEGORIES = (
    "cnic",
    "name",
    "address",
    "account_number",  # consumer number / consumer ID
    "reference_number",
    "meter_number",
    "phone",
    "barcode",  # barcodes and QR codes encode the reference number
)


class RedactionError(Exception):
    pass


def _boxes(manifest: dict, size: tuple[int, int]) -> list[dict]:
    boxes = manifest.get("boxes")
    if not isinstance(boxes, list) or not boxes:
        raise RedactionError("the manifest needs a non-empty 'boxes' list")
    width, height = size
    clean = []
    for number, box in enumerate(boxes, start=1):
        try:
            x, y, w, h = (box[key] for key in ("x", "y", "w", "h"))
        except (KeyError, TypeError):
            raise RedactionError(f"box {number}: needs x, y, w, h") from None
        if not all(type(v) is int for v in (x, y, w, h)):
            raise RedactionError(f"box {number}: x, y, w, h must be whole pixels")
        # Refused, not clipped: a box off the page usually means wrong coordinates.
        if x < 0 or y < 0 or w <= 0 or h <= 0 or x + w > width or y + h > height:
            raise RedactionError(f"box {number}: outside the {width}x{height} image")
        category = box.get("category")
        if category is not None and category not in CATEGORIES:
            raise RedactionError(f"box {number}: unknown category")
        clean.append({"x": x, "y": y, "w": w, "h": h, "category": category})
    return clean


def _require_complete(manifest: dict, boxes: list[dict]) -> list[str]:
    """Every kind of personal data is either boxed or declared absent."""
    absent = manifest.get("not_present", [])
    if not isinstance(absent, list) or not set(map(str, absent)) <= set(CATEGORIES):
        raise RedactionError("'not_present' must list known categories")
    if any(box["category"] is None for box in boxes):
        raise RedactionError("every box needs a category to be written into the repo")
    covered = {box["category"] for box in boxes}
    if covered & set(absent):
        raise RedactionError("a category is both boxed and listed in 'not_present'")
    unaccounted = [c for c in CATEGORIES if c not in covered and c not in absent]
    if unaccounted:
        raise RedactionError(
            "box these or list them in 'not_present': " + ", ".join(unaccounted)
        )
    return sorted(absent)


def _repo_root(path: Path) -> Path | None:
    # `.git` is a file in a worktree and a folder in a normal checkout.
    return next((p for p in path.parents if (p / ".git").exists()), None)


def redact(source: Path, manifest_path: Path | None, out: Path) -> None:
    source, out = source.resolve(), out.resolve()
    if out.suffix != ".png":
        raise RedactionError("the output must be a .png file")
    if out == source:
        raise RedactionError("the output must not overwrite the original")

    root = _repo_root(out)
    # evals/raw/ is gitignored, so it is as private as a path outside the repo.
    committable = root is not None and not out.is_relative_to(root / "evals" / "raw")
    folders = [folder.name for folder in DATA_DIRS.values()]
    if committable and out.parent not in [root / "evals" / name for name in folders]:
        raise RedactionError(
            "inside the repo, redacted images go to a dataset folder: evals/"
            + ", evals/".join(folders)
        )
    if manifest_path is None:
        raise RedactionError("a redaction manifest is required")
    try:
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        raise RedactionError("the manifest could not be read as JSON") from None
    if not isinstance(manifest, dict):
        raise RedactionError("the manifest must be a JSON object")

    with Image.open(source) as opened:
        # Boxes are given for the picture as a viewer shows it.
        image = ImageOps.exif_transpose(opened).convert("RGB")
    boxes = _boxes(manifest, image.size)
    absent = _require_complete(manifest, boxes) if committable else []

    draw = ImageDraw.Draw(image)
    for box in boxes:
        corners = (box["x"], box["y"], box["x"] + box["w"] - 1, box["y"] + box["h"] - 1)
        draw.rectangle(corners, fill=(0, 0, 0))
    # A fresh image carries no EXIF (GPS, device), text chunks or thumbnail.
    clean = Image.frombytes("RGB", image.size, image.tobytes())
    out.parent.mkdir(parents=True, exist_ok=True)
    clean.save(out, "PNG")

    if committable:
        record = {
            "sha256": hashlib.sha256(out.read_bytes()).hexdigest(),
            "boxes": boxes,
            "not_present": absent,
        }
        sidecar_path(out).write_text(json.dumps(record, indent=2) + "\n", encoding="utf-8")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("source", type=Path)
    parser.add_argument("--manifest", type=Path)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args(argv)
    try:
        redact(args.source, args.manifest, args.out)
    except RedactionError as error:
        print(f"refused: {error}", file=sys.stderr)
        return 1
    except OSError as error:
        # The message would include the original's file name.
        print(f"failed: {type(error).__name__}", file=sys.stderr)
        return 1
    print("redacted image written; open it and check every box before committing")
    return 0


if __name__ == "__main__":
    sys.exit(main())
