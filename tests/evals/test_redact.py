import json

import pytest
from PIL import Image, ImageDraw

from evals.redact import CATEGORIES, RedactionError, main, redact

BOX = {"x": 10, "y": 10, "w": 40, "h": 20, "category": "name"}


@pytest.fixture
def source(tmp_path):
    image = Image.new("RGB", (100, 60), "white")
    ImageDraw.Draw(image).rectangle((12, 12, 40, 25), fill="red")
    exif = Image.Exif()
    exif[0x010E] = "private description"
    path = tmp_path / "original.jpg"
    image.save(path, exif=exif)
    return path


@pytest.fixture
def repo(tmp_path):
    root = tmp_path / "repo"
    (root / ".git").mkdir(parents=True)
    (root / ".git" / "HEAD").write_text("ref: refs/heads/main\n")
    return root


def write_manifest(tmp_path, boxes=(BOX,), not_present=None):
    if not_present is None:
        not_present = [c for c in CATEGORIES if c != "name"]
    path = tmp_path / "boxes.json"
    path.write_text(json.dumps({"boxes": list(boxes), "not_present": not_present}))
    return path


def test_box_is_destroyed_and_metadata_dropped(tmp_path, source, repo):
    out = repo / "evals" / "data" / "x-001.png"
    redact(source, write_manifest(tmp_path), out)
    with Image.open(out) as image:
        assert image.crop((10, 10, 50, 30)).getcolors() == [(800, (0, 0, 0))]
        assert image.getpixel((80, 50)) != (0, 0, 0)
        assert not image.getexif() and not image.info
    record = json.loads((out.parent / "x-001.redaction.json").read_text())
    assert record["boxes"] == [BOX]
    assert "original" not in json.dumps(record)


def test_refuses_repo_output_without_manifest(source, repo):
    out = repo / "evals" / "data" / "x-001.png"
    assert main([str(source), "--out", str(out)]) == 1
    assert not out.exists()


@pytest.mark.parametrize(
    "changes",
    [
        {"not_present": []},  # categories unaccounted for
        {"not_present": list(CATEGORIES)},  # contradicts the box
        {"boxes": []},
        {"boxes": [{**BOX, "w": 500}]},
        {"boxes": [{**BOX, "x": 1.5}]},
        {"boxes": [{k: v for k, v in BOX.items() if k != "category"}]},
    ],
)
def test_refuses_bad_manifest(tmp_path, source, repo, changes):
    out = repo / "evals" / "data" / "x-001.png"
    with pytest.raises(RedactionError):
        redact(source, write_manifest(tmp_path, **changes), out)
    assert not out.exists()


def test_refuses_other_repo_folders(tmp_path, source, repo):
    with pytest.raises(RedactionError):
        redact(source, write_manifest(tmp_path), repo / "docs" / "x.png")


def test_refuses_symlink_into_repo(tmp_path, source, repo):
    (repo / "docs").mkdir()
    link = tmp_path / "link"
    link.symlink_to(repo / "docs")
    with pytest.raises(RedactionError):
        redact(source, write_manifest(tmp_path), link / "x.png")


def test_outside_repo_needs_no_categories(tmp_path, source):
    box = {k: v for k, v in BOX.items() if k != "category"}
    out = tmp_path / "preview.png"
    redact(source, write_manifest(tmp_path, [box], []), out)
    assert out.exists() and not (tmp_path / "preview.redaction.json").exists()
