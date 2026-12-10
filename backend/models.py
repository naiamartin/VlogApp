from datetime import date

from sqlalchemy import (
    Boolean,
    Column,
    Date,
    ForeignKey,
    Integer,
    String,
    Table,
    UniqueConstraint,
)

from backend.database import Base


class User(Base):
    __tablename__ = "users"

    id = Column(Integer, primary_key=True, index=True)
    username = Column(String, index=True, unique=True)
    is_admin = Column(Boolean, default=False, nullable=False)
    # Pictures from the bucket user_pictures in supabase
    # pre-processed before upload with image_processing.py
    picture = Column(String, index=True)
    email = Column(String, index=True, unique=True)
    # Id of the user in Supabase Auth (Supabase stores and checks the password)
    auth_id = Column(String, unique=True, nullable=False)


class Blog(Base):
    __tablename__ = "blogs"

    id = Column(Integer, primary_key=True, index=True)
    title = Column(String, index=True)
    text = Column(String, index=True)
    picture = Column(String, nullable=True)


# One user has many blogs
user_blogs = Table(
    "user_blogs",
    Base.metadata,
    Column("user_id", Integer, ForeignKey("users.id"), nullable=False),
    Column("blog_id", Integer, ForeignKey("blogs.id"), nullable=False),
    Column("entry_date", Date, nullable=False, default=date.today),
    UniqueConstraint(
        "user_id", "entry_date", name="one_entry_per_user_per_day"
    ),
)