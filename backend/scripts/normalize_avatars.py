import httpx

from backend import database, models
from backend.routers.api import PICTURE_BUCKET
from backend.services import storage
from backend.services.image_processing import normalize_cutout

# This script normalizes user avatars by downloading the original images, 
# processing them to ensure they are properly formatted, 
# and then uploading the normalized images back to the storage bucket. 
# It also handles errors, skipping users whose images can't be processed

def main() -> None:
    db = database.SessionLocal()
    try:
        for user in db.query(models.User).filter(models.User.picture.isnot(None)).all():
            try:
                original = httpx.get(user.picture, timeout=30).content
                fixed = normalize_cutout(original)
            except Exception as error:  # keep going with the other users
                print(f"skip {user.username}: {error}")
                continue
            old_url = user.picture
            user.picture = storage.upload_image(fixed, PICTURE_BUCKET, "png", "image/png")
            db.commit()
            storage.delete_image(PICTURE_BUCKET, old_url)
            print(f"ok   {user.username}")
    finally:
        db.close()


if __name__ == "__main__":
    main()
