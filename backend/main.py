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


# Health check endpoint
@app.get("/api/health")
def health_check():
    return {"message": "App is running"}


# Connect API endpoints
app.include_router(api.router)
app.include_router(auth.router)
app.include_router(profile.router)
app.include_router(posts.router)


# Serve React frontend.
frontend_dist = Path(__file__).resolve().parent / "dist"  
app.frontend("/", directory=frontend_dist, check_dir=False)