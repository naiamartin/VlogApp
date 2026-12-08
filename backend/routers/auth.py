import logging
import os
from uuid import uuid4

from fastapi import APIRouter, Depends, File, Form, HTTPException, Request, UploadFile

from pydantic import EmailStr
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session
from supabase import create_client

from backend import models
from backend.database import get_db
from backend.routers.api import user_data
from backend.security import password_hash
from backend.services.image_processing import MAX_SIZE, process_image

router = APIRouter(prefix="/api/auth", tags=["authentication"])


@router.post("/login")
def login(
    request: Request,
    username: str = Form(...),
    password: str = Form(...),
    db: Session = Depends(get_db),
):
    user = (
        db.query(models.User)
        .filter(models.User.username == username)
        .first()
    )
    if user is None or not password_hash.verify(password, user.password_hash):
        raise HTTPException(
            status_code=401,
            detail="Username or password is incorrect.",
        )

    request.session.clear()
    request.session["user_id"] = user.id
    return user_data(user)


@router.post("/logout")
def logout(request: Request):
    request.session.clear()
    return {"message": "Logged out."}


@router.post("/register", status_code=201)
def register(
    email: EmailStr = Form(...),
    username: str = Form(...),
    password: str = Form(...),
    picture: UploadFile = File(...),
    db: Session = Depends(get_db),
):
    username = username.strip()
    if not username:
        raise HTTPException(
            status_code=422,
            detail="Username can't be blank.",
        )

    existing_user = (
        db.query(models.User)
        .filter(
            (models.User.username == username)
            | (models.User.email == email)
        )
        .first()
    )
    if existing_user:
        raise HTTPException(
            status_code=409,
            detail="That username or email is already registered.",
        )

    # Supabase credentials are needed to upload the profile picture
    supabase_url = os.getenv("SUPABASE_URL")
    supabase_key = os.getenv("SUPABASE_SERVICE_ROLE_KEY")

    if not supabase_url or not supabase_key:
        raise HTTPException(
            status_code=500,
            detail="Set SUPABASE_URL and SUPABASE_SERVICE_ROLE_KEY in .env.",
        )

    image_bytes = picture.file.read(MAX_SIZE + 1)
    if len(image_bytes) > MAX_SIZE:
        raise HTTPException(
            status_code=400,
            detail="Choose an image smaller than 7 MB.",
        )

    try:
        processed_image = process_image(image_bytes)
    except (OSError, ValueError) as error:
        raise HTTPException(
            status_code=400,
            detail="Choose a valid PNG, JPEG, or WebP image.",
        ) from error

    # Store a processed PNG and save its public URL on the user record
    bucket = os.getenv("SUPABASE_PICTURE_BUCKET", "user_pictures")
    image_path = f"{uuid4().hex}.png"
    supabase = create_client(supabase_url, supabase_key)
    try:
        storage = supabase.storage.from_(bucket)
        storage.upload(
            image_path,
            processed_image,
            file_options={"content-type": "image/png", "upsert": "false"}, 
        )
        image_url = storage.get_public_url(image_path)

    except Exception as error:
        logging.exception("Supabase profile photo upload failed")
        raise HTTPException(
            status_code=502,
            detail="The photo could not be uploaded. Please try again.",
        ) from error

    user = models.User(
        email=email,
        username=username,
        picture=image_url,
        password_hash=password_hash.hash(password),
        is_admin=False,
    )
    db.add(user)

    try:
        db.commit()
    except IntegrityError as error:
        db.rollback()
        try:
            # Remove the uploaded profile photo if the registration fails due to a duplicate username or email
            supabase.storage.from_(bucket).remove([image_path])
        except Exception:
            logging.exception(
                "Could not remove profile photo after registration failed"
            )
        raise HTTPException(
            status_code=409,
            detail="That username or email is already registered.",
        ) from error
    except Exception:
        db.rollback()
        try:
            supabase.storage.from_(bucket).remove([image_path])
        except Exception:
            logging.exception(
                "Could not remove profile photo after registration failed"
            )
        raise

    db.refresh(user)
    return user_data(user)
