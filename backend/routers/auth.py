import logging
import os

from fastapi import APIRouter, Depends, File, Form, HTTPException, Request, UploadFile

from pydantic import EmailStr
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session
from supabase import create_client, AuthApiError
from supabase.client import ClientOptions

from backend import models
from backend.database import get_db
from backend.routers.api import PICTURE_BUCKET, user_data
from backend.services import storage
from backend.services.image_processing import process_image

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
    if user is None:
        raise HTTPException(
            status_code=401,
            detail="Username or password is incorrect.",
        )
    try:
        auth_client().auth.sign_in_with_password({"email": user.email, "password": password})
    except AuthApiError as error:
        if error.code == "email_not_confirmed":
            raise HTTPException(
                status_code=403,
                detail="Please confirm your email first. Check your inbox.",
            ) from error
        raise HTTPException(status_code=401, detail="Username or password is incorrect.") from error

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

    try:
        processed_image = process_image(storage.read_upload(picture))
    except (OSError, ValueError) as error:
        raise HTTPException(
            status_code=400,
            detail="Choose a valid PNG, JPEG, or WebP image.",
        ) from error

    # Store a processed PNG and save its public URL on the user record
    image_url = storage.upload_image(processed_image, PICTURE_BUCKET, "png", "image/png")

    # Create the account in Supabase Auth, which sends the confirmation email
    site_url = os.getenv("SITE_URL", "http://localhost:5173")
    try:
        result = auth_client().auth.sign_up({
            "email": email,
            "password": password,
            "options": {"email_redirect_to": f"{site_url}/login?confirmed=true"},
        })
    except AuthApiError as error:
        storage.delete_image(PICTURE_BUCKET, image_url)
        raise HTTPException(status_code=400, detail=error.message) from error

    user = models.User(
        email=email,
        username=username,
        picture=image_url,
        auth_id=result.user.id,
        is_admin=False,
    )
    db.add(user)

    try:
        db.commit()
    except Exception as error:
        db.rollback()
        # Undo the photo upload and the Supabase account if saving the user fails
        storage.delete_image(PICTURE_BUCKET, image_url)
        try:
            storage.supabase().auth.admin.delete_user(result.user.id)
        except Exception:
            logging.exception("Could not delete Supabase user after failed registration")
        if isinstance(error, IntegrityError):
            raise HTTPException(
                status_code=409,
                detail="That username or email is already registered.",
            ) from error
        raise

    db.refresh(user)
    return user_data(user)


def auth_client():
    # New client each request to avoid issues in shared user case
    return create_client(
        os.environ["SUPABASE_URL"],
        os.environ["SUPABASE_PUBLISHABLE_KEY"],
        options=ClientOptions(auto_refresh_token=False, persist_session=False),
    )