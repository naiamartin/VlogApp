from fastapi import Depends, HTTPException, Request
from pwdlib import PasswordHash
from sqlalchemy.orm import Session

from backend import models
from backend.database import get_db

password_hash = PasswordHash.recommended()


def get_current_user(
    request: Request,
    db: Session = Depends(get_db),
) -> models.User:
    user_id = request.session.get("user_id")
    if user_id is None:
        raise HTTPException(status_code=401, detail="Please log in first.")

    current_user = (
        db.query(models.User)
        .filter(models.User.id == user_id)
        .first()
    )
    if current_user is None:
        request.session.clear()
        raise HTTPException(status_code=401, detail="Please log in again.")

    return current_user
