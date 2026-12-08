from datetime import date

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from backend import models
from backend.database import get_db
from backend.schemas import blog as blog_schema
from backend.security import get_current_user

router = APIRouter()


@router.get("/blogs/", response_model=list[blog_schema.Blog])
def read_blogs(
    skip: int = 0,  # Pagination: number of records to skip
    limit: int = 100,   # Pagination: maximum number of records to return
    current_user: models.User = Depends(get_current_user),  
    db: Session = Depends(get_db),
):
    return (
        # Query the database for blogs associated with the current user
        db.query(models.Blog)
        .join(models.user_blogs, models.Blog.id == models.user_blogs.c.blog_id)
        .filter(models.user_blogs.c.user_id == current_user.id)
        .offset(skip)
        .limit(limit)
        .all()
    )


@router.post("/blogs/", response_model=blog_schema.Blog)
def create_blog(
    blog: blog_schema.BlogCreate,
    current_user: models.User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    posted_today = (
        # Check if the user has already posted a blog today
        db.query(models.user_blogs.c.blog_id)
        .filter(
            models.user_blogs.c.user_id == current_user.id,
            models.user_blogs.c.entry_date == date.today(),
        )
        .first()
    )
    if posted_today:
        raise HTTPException(
            status_code=409,
            detail="One entry per day is allowed",
        )

    db_blog = models.Blog(**blog.model_dump())
    db.add(db_blog)
    db.flush()
    db.execute(
        models.user_blogs.insert().values(
            user_id=current_user.id,
            blog_id=db_blog.id,
            entry_date=date.today(),
        )
    )
    db.commit()
    db.refresh(db_blog)
    return db_blog


@router.get("/blogs/{blog_id}", response_model=blog_schema.Blog)
def read_blog(
    blog_id: int,
    current_user: models.User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    db_blog = (
        db.query(models.Blog)
        .join(models.user_blogs, models.Blog.id == models.user_blogs.c.blog_id)
        .filter(
            models.Blog.id == blog_id,
            models.user_blogs.c.user_id == current_user.id,
        )
        .first()
    )
    if db_blog is None:
        raise HTTPException(status_code=404, detail="Blog not found")
    return db_blog


@router.put("/blogs/{blog_id}", response_model=blog_schema.Blog)
def update_blog(
    blog_id: int,
    blog: blog_schema.BlogUpdate,
    current_user: models.User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    db_blog = (
        db.query(models.Blog)
        .join(models.user_blogs, models.Blog.id == models.user_blogs.c.blog_id)
        .filter(
            models.Blog.id == blog_id,
            models.user_blogs.c.user_id == current_user.id,
        )
        .first()
    )
    if db_blog is None:
        raise HTTPException(status_code=404, detail="Blog not found")

    for field, value in blog.model_dump(exclude_unset=True).items():
        setattr(db_blog, field, value)

    db.commit()
    db.refresh(db_blog)
    return db_blog


@router.delete("/blogs/{blog_id}")
def delete_blog(
    blog_id: int,
    current_user: models.User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    db_blog = (
        db.query(models.Blog)
        .join(models.user_blogs, models.Blog.id == models.user_blogs.c.blog_id)
        .filter(
            models.Blog.id == blog_id,
            models.user_blogs.c.user_id == current_user.id,
        )
        .first()
    )
    if db_blog is None:
        raise HTTPException(status_code=404, detail="Blog not found")

    db.execute(
        models.user_blogs.delete().where(
            models.user_blogs.c.blog_id == blog_id
        )
    )
    db.delete(db_blog)
    db.commit()
    return {
        "message": "Blog deleted successfully",
    }
