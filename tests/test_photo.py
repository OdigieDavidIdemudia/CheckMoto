from __future__ import annotations

import sys
from pathlib import Path

from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app.photo_prep import MAX_EDGE, prepare_photo

TMP = Path(__file__).resolve().parent / ".tmp_photo"


def make_photo(path: Path, size: tuple[int, int], orientation: int | None = None) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    image = Image.new("RGB", size, (12, 25, 44))
    for x in range(0, size[0], 40):
        for y in range(0, size[1], 40):
            image.putpixel((x, y), (16, 185, 129))
    if orientation:
        exif = image.getexif()
        exif[0x0112] = orientation  # Orientation tag
        image.save(path, format="JPEG", exif=exif)
    else:
        image.save(path, format="JPEG")
    return path


def main() -> None:
    # .jpeg exercises the extension change and source cleanup; same-name .jpg is
    # overwritten in place by design.
    source = make_photo(TMP / "dashboard.jpeg", (3000, 2000), orientation=6)
    with Image.open(source) as opened:
        assert opened.size == (3000, 2000)

    result = prepare_photo(source)

    assert result.suffix == ".jpg", result.suffix
    assert not source.exists(), "source should be replaced by the normalised file"

    with Image.open(result) as opened:
        width, height = opened.size
        # EXIF orientation 6 rotates 90 degrees: 3000x2000 becomes 2000x3000,
        # then the long edge is capped at MAX_EDGE.
        assert max(width, height) <= MAX_EDGE, (width, height)
        assert height > width, (width, height)
        assert len(opened.getexif()) == 0, "metadata should be stripped"

    result.unlink()
    TMP.rmdir()
    print(f"Photo prep test passed: {width}x{height}, metadata stripped.")


if __name__ == "__main__":
    main()
