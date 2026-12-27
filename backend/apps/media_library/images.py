"""Checks an uploaded picture and makes the copies the website uses.

The file name and the type claimed by the browser are never trusted: Pillow
opens the data itself and may only use its JPEG, PNG and WebP readers. Every
picture is decoded and saved again as WebP, so nothing but the pixels of the
upload is kept (no GPS position, camera data, comments or attached files).
"""

from __future__ import annotations

import hashlib
import io
import threading
from dataclasses import dataclass, field

from django.conf import settings
from PIL import Image, ImageCms, ImageOps

FORMATS = ("JPEG", "PNG", "WEBP")
#: Longest side of each copy; "full" is the largest one that is kept.
SIZES = {"thumb": 320, "medium": 800, "large": 1600, "full": 2560}
MIN_SIDE = 16
MAX_SIDE = 12_000
LOSSLESS_LIMIT = 3 * 1024 * 1024
#: One picture at a time, so that several uploads cannot fill the memory.
_one_at_a_time = threading.Lock()


class ImageRefused(Exception):
    """The message is shown to the administrator."""


@dataclass
class Processed:
    width: int
    height: int
    transparent: bool
    source_format: str
    source_sha256: str
    copies: dict[str, bytes] = field(default_factory=dict)
    files: dict[str, dict] = field(default_factory=dict)

    @property
    def total_bytes(self) -> int:
        return sum(len(data) for data in self.copies.values())


def process(upload, *, lossless: bool = False) -> Processed:
    limit = settings.MEDIA_LIBRARY["MAX_BYTES"]
    if upload.size > limit:
        raise ImageRefused(f"Use an image of {limit // (1024 * 1024)} MB or less.")
    if not upload.size:
        raise ImageRefused("This file is empty.")
    digest = hashlib.sha256()
    for chunk in upload.chunks():
        digest.update(chunk)
    upload.seek(0)
    with _one_at_a_time:
        try:
            return _process(upload, digest.hexdigest(), lossless)
        except ImageRefused:
            raise
        except Image.DecompressionBombError:
            raise ImageRefused(_too_large()) from None
        except MemoryError:
            raise ImageRefused("This image needs too much memory. Make it smaller.") from None
        except Exception:
            # Pillow reports damaged files with many kinds of errors.
            raise ImageRefused(
                "This file is damaged or is not a JPEG, PNG or WebP image."
            ) from None


def _too_large() -> str:
    megapixels = settings.MEDIA_LIBRARY["MAX_PIXELS"] // 1_000_000
    return f"This image has too many pixels. Use {megapixels} megapixels or fewer."


def _process(upload, sha256: str, lossless: bool) -> Processed:
    with Image.open(upload, formats=FORMATS) as source:
        # Some phones store a second picture inside a JPEG ("MPO"); the first is used.
        source_format = "JPEG" if source.format == "MPO" else source.format
        if source_format not in FORMATS:
            raise ImageRefused("Use a JPEG, PNG or WebP image.")
        width, height = source.size
        if width * height > settings.MEDIA_LIBRARY["MAX_PIXELS"] or max(width, height) > MAX_SIDE:
            raise ImageRefused(_too_large())
        if min(width, height) < MIN_SIDE:
            raise ImageRefused(f"Use an image of at least {MIN_SIDE} by {MIN_SIDE} pixels.")
        if source_format != "JPEG" and getattr(source, "n_frames", 1) > 1:
            raise ImageRefused("Moving images are not supported. Use a still image.")
        if source_format == "JPEG":
            # Large photos are read at a reduced size, which saves a lot of memory.
            scale = min(1, SIZES["full"] / max(width, height))
            source.draft("RGB", (int(width * scale), int(height * scale)))
        source.load()
        if source.mode in ("L", "LA", "RGB", "RGBA", "CMYK") and "transparency" not in source.info:
            # Made smaller before any copy is made, again to save memory.
            source.thumbnail((SIZES["full"], SIZES["full"]), Image.Resampling.LANCZOS)
        picture = _clean(source)

    picture.thumbnail((SIZES["full"], SIZES["full"]), Image.Resampling.LANCZOS)
    transparent = picture.mode == "RGBA"
    result = Processed(*picture.size, transparent, source_format, sha256)
    try_lossless = lossless or source_format == "PNG"
    for name, side in sorted(SIZES.items(), key=lambda item: -item[1]):
        if name != "full" and max(result.width, result.height) <= side:
            continue  # the picture itself is already this small
        copy = picture
        if name != "full":
            copy = picture.copy()
            copy.thumbnail((side, side), Image.Resampling.LANCZOS, reducing_gap=3.0)
        data = _encode(copy, try_lossless)
        result.copies[name] = data
        result.files[name] = {
            "width": copy.width,
            "height": copy.height,
            "bytes": len(data),
            "sha256": hashlib.sha256(data).hexdigest(),
        }
    return result


def _clean(source: Image.Image) -> Image.Image:
    """Upright, standard colours, RGB or RGBA, and without any attached data."""
    profile = source.info.get("icc_profile")
    transparent = source.has_transparency_data
    picture = ImageOps.exif_transpose(source)
    alpha = None
    if transparent:
        alpha = picture.convert("RGBA").getchannel("A")
        if alpha.getextrema()[0] == 255:
            alpha = None  # nothing in it is actually see-through
    if profile and picture.mode in ("RGB", "CMYK", "L"):
        picture = _standard_colours(picture, profile)
    picture = picture.convert("RGB")
    if alpha is not None:
        picture.putalpha(alpha)
    picture.info = {}
    return picture


def _standard_colours(picture: Image.Image, profile: bytes) -> Image.Image:
    """Phones often use a wider colour range; browsers expect sRGB."""
    try:
        return ImageCms.profileToProfile(
            picture,
            ImageCms.ImageCmsProfile(io.BytesIO(profile)),
            ImageCms.createProfile("sRGB"),
            outputMode="RGB",
        )
    except (ImageCms.PyCMSError, OSError, ValueError):
        return picture


def _encode(picture: Image.Image, try_lossless: bool) -> bytes:
    if try_lossless:
        out = io.BytesIO()
        picture.save(out, "WEBP", lossless=True, quality=60, method=3)
        if out.tell() <= LOSSLESS_LIMIT:
            return out.getvalue()
    out = io.BytesIO()
    picture.save(out, "WEBP", quality=86, method=4)
    return out.getvalue()


# --- square crops for testimonial photos (Stage 5-3, decision M5) ------------------------------

#: Testimonial photos must be at least this size (both sides).
TESTIMONIAL_MIN_SIDE = 400
#: Square copies: name -> side. Made from the stored "full" copy, centred, and
#: kept next to the other copies of the same version. The original copies are
#: never changed, so the full picture stays available.
SQUARE_SIZES = {"square": 800, "squaresm": 320}


def square_copies(full_copy: bytes) -> dict[str, bytes]:
    """Centre-cropped square copies of a stored picture, as WebP."""
    with _one_at_a_time:
        with Image.open(io.BytesIO(full_copy), formats=("WEBP",)) as source:
            source.load()
            picture = source.copy()
    side = min(picture.size)
    left, top = (picture.width - side) // 2, (picture.height - side) // 2
    square = picture.crop((left, top, left + side, top + side))
    result = {}
    for name, longest in SQUARE_SIZES.items():
        copy = square.copy()
        copy.thumbnail((longest, longest), Image.Resampling.LANCZOS)
        result[name] = _encode(copy, False)
    return result
