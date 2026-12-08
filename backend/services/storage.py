"""Small helpers to upload / delete public images in Supabase Storage."""
import logging
import os
from uuid import uuid4

from fastapi import HTTPException, UploadFile
from supabase import create_client

from backend.services.image_processing import MAX_SIZE

client = None  # created once, reused by every request


def supabase():
    global client
    if client is None:
        url = os.getenv("SUPABASE_URL")
        key = os.getenv("SUPABASE_SERVICE_ROLE_KEY")
        if not url or not key:
            raise HTTPException(
                status_code=500,
                detail="Set SUPABASE_URL and SUPABASE_SERVICE_ROLE_KEY in .env.",
            )
        client = create_client(url, key)
    return client


def read_upload(picture: UploadFile) -> bytes:
    data = picture.file.read(MAX_SIZE + 1)
    if len(data) > MAX_SIZE:
        raise HTTPException(status_code=400, detail="Choose an image smaller than 7 MB.")
    return data


def upload_image(data: bytes, bucket: str, ext: str, content_type: str, prefix: str = "") -> str:
    # Upload bytes and return the public URL
    path = f"{prefix}{uuid4().hex}.{ext}"
    try:
        storage = supabase().storage.from_(bucket)
        storage.upload(
            path, data,
            file_options={"content-type": content_type, "upsert": "false"}, 
        )
        return storage.get_public_url(path)
    except HTTPException:
        raise
    except Exception as error:
        logging.exception("Supabase upload failed")
        # Also written (with the full traceback) to server.log
        raise HTTPException(
            status_code=502,
            detail=f"The photo could not be uploaded to Supabase: {str(error)[:200]}",
        ) from error


def delete_image(bucket: str, url: str | None) -> None:
    # Best effort: never raises (an orphan file is not worth an error)
    if not url or f"/{bucket}/" not in url:
        return
    path = url.split(f"/{bucket}/", 1)[1].split("?")[0]
    try:
        supabase().storage.from_(bucket).remove([path])  # from_ is a method from the supabase client -> bucket connection
    except Exception:
        logging.exception("Could not remove old image %s", path)
