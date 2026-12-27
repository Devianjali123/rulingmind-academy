"""Which pictures are accepted, and what is kept of them."""

from __future__ import annotations

import io

import pytest
from PIL import Image

from apps.media_library import images

from .helpers import as_file, gradient, picture


def process(data: bytes, **options) -> images.Processed:
    return images.process(as_file(data), **options)


def opened(done: images.Processed, size="full") -> Image.Image:
    return Image.open(io.BytesIO(done.copies[size]))


@pytest.mark.parametrize("fmt", ["JPEG", "PNG", "WEBP"])
def test_accepted_formats_become_clean_webp(fmt):
    done = process(picture(fmt=fmt))
    assert (done.width, done.height, done.source_format) == (400, 300, fmt)
    for name in done.copies:
        assert opened(done, name).format == "WEBP"


def test_sizes_for_the_website():
    done = process(gradient((3000, 2000)))
    sizes = {name: (row["width"], row["height"]) for name, row in done.files.items()}
    assert sizes == {
        "full": (2560, 1707),
        "large": (1600, 1067),
        "medium": (800, 533),
        "thumb": (320, 213),
    }
    assert done.files["thumb"]["bytes"] < 30_000
    assert (done.width, done.height) == (2560, 1707)


def test_small_pictures_are_not_enlarged():
    assert set(process(picture((300, 200))).copies) == {"full"}
    assert set(process(picture((600, 200))).copies) == {"full", "thumb"}


def test_gps_camera_data_and_comments_are_removed():
    exif = Image.Exif()
    exif[0x010F] = "SecretCamera"
    exif.get_ifd(0x8825)[1] = "N"
    exif.get_ifd(0x8825)[2] = (17.0, 23.0, 6.0)
    data = picture(exif=exif, comment=b"SecretComment")
    assert b"SecretCamera" in data
    done = process(data)
    for name, kept in done.copies.items():
        assert b"Secret" not in kept and b"EXIF" not in kept and b"XMP" not in kept
        assert not opened(done, name).getexif()


def test_phone_photos_are_turned_upright():
    exif = Image.Exif()
    exif[0x0112] = 6  # held sideways
    done = process(picture((400, 300), exif=exif))
    assert (done.width, done.height) == (300, 400)


def test_transparency_is_kept_only_where_it_exists():
    clear = process(picture(fmt="PNG", mode="RGBA", color=(255, 0, 0, 0)))
    solid = process(picture(fmt="PNG", mode="RGBA", color=(255, 0, 0, 255)))
    assert clear.transparent and opened(clear).mode == "RGBA"
    assert not solid.transparent and opened(solid).mode == "RGB"


@pytest.mark.parametrize("mode", ["L", "LA", "P", "1", "I;16"])
def test_other_png_colour_kinds(mode):
    out = io.BytesIO()
    Image.new(mode, (60, 40)).save(out, "PNG")
    assert process(out.getvalue()).width == 60


def test_print_colours_are_converted():
    assert opened(process(picture(mode="CMYK", color=(0, 90, 90, 0)))).mode == "RGB"


def test_logos_keep_exact_colours():
    done = process(picture(fmt="PNG", color=(196, 154, 66)), lossless=True)
    assert opened(done).convert("RGB").getpixel((5, 5)) == (196, 154, 66)


def animated(fmt: str) -> bytes:
    out = io.BytesIO()
    frames = [Image.new("RGB", (50, 50), color) for color in ("red", "blue")]
    frames[0].save(out, fmt, save_all=True, append_images=frames[1:])
    return out.getvalue()


@pytest.mark.parametrize(
    ("data", "words"),
    [
        (b"", "empty"),
        (b"<svg xmlns='http://www.w3.org/2000/svg'><script>alert(1)</script></svg>", "damaged"),
        (b"MZ\x90\x00 not a picture", "damaged"),
        (b"%PDF-1.7 not a picture", "damaged"),
        (b"\xff\xd8\xff\xe0 only the first bytes", "damaged"),
        (picture(fmt="GIF"), "damaged"),
        (picture(fmt="BMP"), "damaged"),
        (picture(fmt="TIFF"), "damaged"),
        (animated("PNG"), "Moving"),
        (animated("WEBP"), "Moving"),
        (picture((10, 200)), "at least"),
        (picture((12_500, 20), fmt="PNG"), "too many pixels"),
        (picture((6000, 5000), fmt="PNG"), "too many pixels"),
        (picture((20_000, 20_000), fmt="PNG", mode="1", color=0), "too many pixels"),
    ],
    ids=[
        "empty svg exe pdf start-only gif bmp tiff apng moving-webp tiny long 30mp bomb".split()[n]
        for n in range(14)
    ],
)
def test_refused_files(data, words):
    with pytest.raises(images.ImageRefused, match=words):
        process(data)


def test_cut_off_file_is_refused():
    data = gradient((1200, 800))
    with pytest.raises(images.ImageRefused, match="damaged"):
        process(data[: len(data) // 2])


def test_too_many_bytes(settings):
    settings.MEDIA_LIBRARY = {**settings.MEDIA_LIBRARY, "MAX_BYTES": 1000}
    with pytest.raises(images.ImageRefused, match="MB or less"):
        process(gradient((800, 600)))


def test_the_file_name_does_not_matter():
    file = as_file(picture(fmt="PNG"), name="../../evil.php", content_type="text/html")
    assert images.process(file).source_format == "PNG"
