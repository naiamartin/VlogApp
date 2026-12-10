from datetime import date

import logging
import os

from fastapi import APIRouter, Depends, File, HTTPException, Request, UploadFile
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from backend import models
from backend.database import get_db
from backend.schemas.blog import BlogCreate
from backend.schemas.user import ProfileUpdate
from backend.services import storage
from backend.services.image_processing import process_image

PICTURE_BUCKET = os.getenv("SUPABASE_PICTURE_BUCKET", "user_pictures")
# Entry photos live in the same (public) bucket (files named entry_<id>.png)
# so no new bucket is needed
ENTRY_BUCKET = os.getenv("SUPABASE_ENTRY_BUCKET", PICTURE_BUCKET)

router = APIRouter(prefix="/api", tags=["frontend API"])


def get_logged_in_user(
    request: Request,
    db: Session = Depends(get_db),
):
    # The normal login route stores the user's ID in this session
    # For API calls, return JSON 401 instead of redirecting to an HTML page
    user_id = request.session.get("user_id")
    if user_id is None:
        raise HTTPException(status_code=401, detail="Please log in first.")

    user = db.query(models.User).filter(models.User.id == user_id).first()
    if user is None:
        request.session.clear()
        raise HTTPException(status_code=401, detail="Please log in again.")

    return user


def user_data(user):
    # Do not send email, password hash or admin information to the UI
    return {
        "id": user.id,
        "username": user.username,
        "picture": user.picture,
    }


@router.get("/me")
def read_me(current_user=Depends(get_logged_in_user)):
    return {**user_data(current_user), "email": current_user.email}


@router.post("/entries", status_code=201)
def create_entry(
    entry: BlogCreate,
    current_user=Depends(get_logged_in_user),
    db: Session = Depends(get_db),
):
    # One entry per user per day is also enforced by the database constraint
    title = entry.title.strip()
    text = entry.text.strip()
    if not title or not text:
        raise HTTPException(
            status_code=422,
            detail="Please add a title and an entry.",
        )

    already_today = (
        db.query(models.user_blogs.c.blog_id)
        .filter(
            models.user_blogs.c.user_id == current_user.id,
            models.user_blogs.c.entry_date == date.today(),
        )
        .first()
    )
    if already_today is not None:
        raise HTTPException(
            status_code=409,
            detail="You have already added an entry today.",
        )

    blog = models.Blog(title=title, text=text)
    db.add(blog)
    try:
        db.flush()
        db.execute(
            models.user_blogs.insert().values(
                user_id=current_user.id,
                blog_id=blog.id,
                entry_date=date.today(),
            )
        )
        db.commit()
    except IntegrityError as error:
        db.rollback()
        already_posted = (
            db.query(models.user_blogs.c.blog_id)
            .filter(
                models.user_blogs.c.user_id == current_user.id,
                models.user_blogs.c.entry_date == date.today(),
            )
            .first()
            is not None
        )
        if already_posted:
            raise HTTPException(
                status_code=409,
                detail="You have already added an entry today.",
            ) from error
        raise

    return {
        "id": blog.id,
        "title": blog.title,
        "text": blog.text,
        "picture": blog.picture,
        "entry_date": date.today().isoformat(),
    }


@router.patch("/me")
def update_me(
    updates: ProfileUpdate,
    current_user=Depends(get_logged_in_user),
    db: Session = Depends(get_db),
):
    duplicate = (
        db.query(models.User)
        .filter(
            models.User.id != current_user.id,
            (models.User.username == updates.username)
            | (models.User.email == updates.email),
        )
        .first()
    )
    if duplicate is not None:
        raise HTTPException(
            status_code=409,
            detail="That username or email is already registered.",
        )

    # Email and password live in Supabase Auth, so update them there first
    changes = {}
    if updates.email != current_user.email:
        changes["email"] = updates.email
        changes["email_confirm"] = True
    if updates.password:
        changes["password"] = updates.password

    if changes:
        try:
            storage.supabase().auth.admin.update_user_by_id(current_user.auth_id, changes)
        except Exception as error:
            logging.exception("Supabase user update failed")
            raise HTTPException(
                status_code=400,
                detail="Could not update your email or password.",
            ) from error

    current_user.username = updates.username
    current_user.email = updates.email
    try:
        db.commit()
    except IntegrityError as error:
        db.rollback()
        raise HTTPException(
            status_code=409,
            detail="That username or email is already registered.",
        ) from error

    db.refresh(current_user)
    return {**user_data(current_user), "email": current_user.email}


@router.put("/me/picture")
def update_my_picture(
    picture: UploadFile = File(...),
    current_user=Depends(get_logged_in_user),
    db: Session = Depends(get_db),
):
    # Same processing as registration (resize + background removal)
    try:
        processed = process_image(storage.read_upload(picture))
    except (OSError, ValueError) as error:
        raise HTTPException(
            status_code=400, detail="Choose a valid PNG, JPEG, or WebP image."
        ) from error

    old_url = current_user.picture
    current_user.picture = storage.upload_image(
        processed, PICTURE_BUCKET, "png", "image/png"
    )
    db.commit()
    storage.delete_image(PICTURE_BUCKET, old_url)
    return {**user_data(current_user), "email": current_user.email}


def own_entry(db: Session, user_id: int, blog_id: int):
    row = (
        db.query(models.Blog, models.user_blogs.c.entry_date)
        .join(models.user_blogs, models.Blog.id == models.user_blogs.c.blog_id)
        .filter(
            models.user_blogs.c.user_id == user_id,
            models.user_blogs.c.blog_id == blog_id,
        )
        .first()
    )
    if row is None:
        raise HTTPException(status_code=404, detail="Entry not found.")
    return row


@router.patch("/entries/{blog_id}")
def edit_entry(
    blog_id: int,
    entry: BlogCreate,
    current_user=Depends(get_logged_in_user),
    db: Session = Depends(get_db),
):
    blog, entry_date = own_entry(db, current_user.id, blog_id)
    if entry_date != date.today():
        # Check if the entry was written today, otherwise it can't be edited
        raise HTTPException(
            status_code=403,
            detail="An entry can only be edited on the day it was written.",
        )
    title = entry.title.strip()
    text = entry.text.strip()
    if not title or not text:
        raise HTTPException(status_code=422, detail="Please add a title and an entry.")

    blog.title = title
    blog.text = text
    db.commit()
    return {"id": blog.id, "title": blog.title, "text": blog.text}


@router.delete("/entries/{blog_id}")
def delete_entry(
    blog_id: int,
    current_user=Depends(get_logged_in_user),  # Only the owner can delete an entry
    db: Session = Depends(get_db),
):
    blog, _ = own_entry(db, current_user.id, blog_id)
    picture_url = blog.picture
    db.execute(models.user_blogs.delete().where(models.user_blogs.c.blog_id == blog_id))
    db.delete(blog)
    db.commit()
    storage.delete_image(ENTRY_BUCKET, picture_url)
    return {"message": "Entry deleted"}


@router.post("/entries/{blog_id}/picture")
def add_entry_picture(
    blog_id: int,
    picture: UploadFile = File(...),
    current_user=Depends(get_logged_in_user),
    db: Session = Depends(get_db),
):
    # Only the owner can attach a photo to an entry
    owns_entry = (
        db.query(models.user_blogs.c.blog_id)
        .filter(
            models.user_blogs.c.user_id == current_user.id,
            models.user_blogs.c.blog_id == blog_id,
        )
        .first()
    )
    if owns_entry is None:
        raise HTTPException(status_code=404, detail="Entry not found.")

    try:
        # the optional OOTD or default avatar
        processed = process_image(storage.read_upload(picture))
    except (OSError, ValueError) as error:
        raise HTTPException(
            status_code=400, detail="Choose a valid PNG, JPEG, or WebP image."
        ) from error

    blog = db.query(models.Blog).filter(models.Blog.id == blog_id).first()
    blog.picture = storage.upload_image(
        processed, ENTRY_BUCKET, "png", "image/png", prefix="entry_"
    )
    db.commit()
    return {"id": blog.id, "picture": blog.picture}


@router.get("/users")
def read_friends(
    current_user=Depends(get_logged_in_user),
    db: Session = Depends(get_db),
):
    # The friend carousel contains everyone except the logged-in user
    users = (
        db.query(models.User)
        .filter(models.User.id != current_user.id)
        .order_by(models.User.username)
        .all()
    )
    return [user_data(user) for user in users]


def _library(db: Session, user_id: int):
    user = db.query(models.User).filter(models.User.id == user_id).first()
    if user is None:
        raise HTTPException(status_code=404, detail="User not found.")

    # The shelf only needs id, title and date: do not send every entry's text
    rows = (
        db.query(models.Blog.id, models.Blog.title, models.user_blogs.c.entry_date)
        .join(models.user_blogs, models.Blog.id == models.user_blogs.c.blog_id)
        .filter(models.user_blogs.c.user_id == user_id)
        .order_by(models.user_blogs.c.entry_date.desc())
        .all()
    )
    return {
        "user": user_data(user),
        "entries": [
            {"id": id_, "title": title, "entry_date": entry_date.isoformat()}  # isoformat() is needed for JSON serialization
            for id_, title, entry_date in rows
        ],
    }


# One request gives the page everything it needs (profile + shelf)
# "me" must be declared before the {user_id} route
@router.get("/users/me/library")
def read_my_library(
    current_user=Depends(get_logged_in_user),
    db: Session = Depends(get_db),
):
    return _library(db, current_user.id)


@router.get("/users/{user_id}/library")
def read_user_library(
    user_id: int,
    current_user=Depends(get_logged_in_user),  # Only logged-in users can see other users' libraries
    db: Session = Depends(get_db),
):
    return _library(db, user_id)


@router.get("/users/{user_id}")
def read_profile(
    user_id: int,
    current_user=Depends(get_logged_in_user),
    db: Session = Depends(get_db),
):
    user = db.query(models.User).filter(models.User.id == user_id).first()
    if user is None:
        raise HTTPException(status_code=404, detail="User not found.")
    return user_data(user)


@router.get("/users/{user_id}/blogs")
def read_user_blogs(
    user_id: int,
    current_user=Depends(get_logged_in_user),
    db: Session = Depends(get_db),
):
    user = db.query(models.User).filter(models.User.id == user_id).first()
    if user is None:
        raise HTTPException(status_code=404, detail="User not found.")

    # entry_date belongs to the user_blogs relationship table not Blog
    entries = (
        db.query(models.Blog, models.user_blogs.c.entry_date)
        .join(models.user_blogs, models.Blog.id == models.user_blogs.c.blog_id)
        .filter(models.user_blogs.c.user_id == user_id)
        .order_by(models.user_blogs.c.entry_date.desc())
        .all()
    )

    return [
        {
            "id": blog.id,
            "title": blog.title,
            "text": blog.text,
            "picture": blog.picture,
            "entry_date": entry_date.isoformat(),
        }
        for blog, entry_date in entries
    ]


@router.get("/users/{user_id}/blogs/{blog_id}")
def read_user_blog(
    user_id: int,
    blog_id: int,
    current_user=Depends(get_logged_in_user),
    db: Session = Depends(get_db),
):
    # Joining through user_blogs ensures the entry really belongs to this user
    result = (
        db.query(models.Blog, models.user_blogs.c.entry_date)
        .join(models.user_blogs, models.Blog.id == models.user_blogs.c.blog_id)
        .filter(
            models.user_blogs.c.user_id == user_id,
            models.user_blogs.c.blog_id == blog_id,
        )
        .first()
    )

    if result is None:
        raise HTTPException(status_code=404, detail="Entry not found.")

    blog, entry_date = result
    owner = db.query(models.User).filter(models.User.id == user_id).first()
    return {
        "id": blog.id,
        "title": blog.title,
        "text": blog.text,
        "picture": blog.picture,
        "entry_date": entry_date.isoformat(),
        "user": user_data(owner),  # so the entry page needs only ONE request
        "is_owner": owner.id == current_user.id,
        "editable": owner.id == current_user.id and entry_date == date.today(),
    }