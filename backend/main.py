import logging
import os
from pathlib import Path
import secrets

from fastapi import FastAPI
from starlette.middleware.sessions import SessionMiddleware

from backend import database, models
from backend.routers import api, auth, posts, profile

logging.basicConfig(
    filename=Path(__file__).resolve().parent.parent / "server.log",
    encoding="utf-8",
    level=logging.INFO,
)

# Create database tables if they do not exist yet.
models.Base.metadata.create_all(bind=database.engine)

app = FastAPI()

app.add_middleware(
    SessionMiddleware,
    secret_key=os.getenv("SESSION_SECRET") or secrets.token_urlsafe(32),
    max_age=60 * 60 * 24 * 7,
    same_site="lax",
    https_only=os.getenv("COOKIE_SECURE", "false").lower() == "true",
)


@app.get("/")
def read_root():
    return {"message": "Hello, Microservice!"}


# Connect the endpoints defined in each router.
app.include_router(api.router)
app.include_router(auth.router)
app.include_router(profile.router)
app.include_router(posts.router)
