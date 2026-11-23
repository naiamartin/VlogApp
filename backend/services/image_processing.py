import io
import rembg
from PIL import Image, ImageOps


IMG_FORMATS = {"PNG", "JPEG", "WEBP", "JPG"}  # Allowed formats
MAX_SIZE = 7 * 1024 * 1024  # 7 MB max to avoid DoS

_session = None

INPUT_MAX = 1000    # px: size sent to the background remover (was 300 -> blurry)
SUBJECT_MAX = 800   # px: every cut-out ends up this tall (or this wide)

def clear_all_metadata(img_bytes: bytes):
    if len(img_bytes) > MAX_SIZE:
        raise ValueError("File is too large")

    try:
        img = Image.open(io.BytesIO(img_bytes))
    except (Image.UnidentifiedImageError, Image.DecompressionBombError) as error:
        raise ValueError("Invalid or oversized image") from error

    with img:
        if img.format not in IMG_FORMATS:
            raise ValueError("Unsupported format")

        fmt = img.format
        safe_img = ImageOps.exif_transpose(img)
        safe_img.info.clear()

        out = io.BytesIO()
        safe_img.save(out, fmt)

    return out.getvalue()


def resize_image(img_bytes: bytes, size=(INPUT_MAX, INPUT_MAX)) -> bytes:
    with Image.open(io.BytesIO(img_bytes)) as img:
        img = img.convert("RGBA")
        # Keeps aspect ratio 
        res = ImageOps.contain(img, size, Image.Resampling.LANCZOS)
        out = io.BytesIO()
        res.save(out, format="PNG")
        return out.getvalue()


def remove_background(img_bytes: bytes) -> bytes:
    global _session
    if _session is None:
        _session = rembg.new_session("u2net")
    return rembg.remove(img_bytes, session=_session)


def normalize_cutout(img_bytes: bytes) -> bytes:
    """Crop a background-removed image tightly around the subject and scale
    it to a standard size, so every avatar / OOTD has the same height no
    matter how much empty space the original photo had. Returns a transparent
    PNG (the format the Supabase bucket already accepts)."""
    with Image.open(io.BytesIO(img_bytes)) as img:
        img = img.convert("RGBA")
        # ignore nearly-transparent specks when looking for the subject
        mask = img.getchannel("A").point(lambda a: 255 if a > 24 else 0)
        box = mask.getbbox()
        if box is None:
            raise ValueError("No person found in the image")
        img = ImageOps.contain(
            img.crop(box), (SUBJECT_MAX, SUBJECT_MAX), Image.Resampling.LANCZOS
        )
        out = io.BytesIO()
        img.save(out, format="PNG", optimize=True)
        return out.getvalue()


def process_image(img_bytes: bytes) -> bytes:
    """Avatar and OOTD: clean metadata -> resize -> remove background ->
    tight crop + standard size. Final output is a transparent PNG."""
    clean = clear_all_metadata(img_bytes)
    small = resize_image(clean)          # resize before rembg: much faster
    return normalize_cutout(remove_background(small))
