import io
import httpx
import os
from PIL import Image, ImageOps


IMG_FORMATS = {"PNG", "JPEG", "WEBP", "JPG"}  # Allowed formats
MAX_SIZE = 7 * 1024 * 1024  # 7 MB max to avoid DoS


INPUT_MAX = 500    # px: size sent to the background remover (was 300 -> blurry)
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
    response = httpx.post(
        "https://api.cutoutlabs.com/v1.0/removebg",
        headers={
            "X-Api-Key": os.environ["CUTOUTLABS_API_KEY"]
        },
        files={
            "image_file": (
                "avatar.png",
                img_bytes,
                "image/png"
            )
        },
        data={
            "size":"auto",
            "format": "png"
        },
        timeout=60.0
    )

    response.raise_for_status()

    # The API returns the processed PNG directly
    return response.content


def normalize_cutout(img_bytes: bytes) -> bytes:
    # Crops an image around the colored part (crops transparent part)
    # to mantain avatars sizes similar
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
    # Process an image through all the steps
    clean = clear_all_metadata(img_bytes)  # 1. clears metadata
    small = resize_image(clean)  # 2. resize before rembg (much faster)
    return normalize_cutout(remove_background(small))  # 3. normalize cutout for mantaining sizes
