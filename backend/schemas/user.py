from pydantic import BaseModel, ConfigDict, EmailStr, field_validator


# Base schema with common attributes
class UserBase(BaseModel):
    email: EmailStr
    username: str
    picture: str | None = None
    is_admin: bool = False


# Schema for creating a new user
class UserCreate(BaseModel):
    email: EmailStr
    username: str
    picture: str | None = None
    password: str
    model_config = ConfigDict(extra="forbid")


# Schema for updating a user
class UserUpdate(UserBase):
    email: EmailStr | None = None
    username: str | None = None
    picture: str | None = None
    is_admin: bool | None = None
    password: str | None = None


class ProfileUpdate(BaseModel):
    email: EmailStr
    username: str
    password: str | None = None  # leave empty to keep the current password
    model_config = ConfigDict(extra="forbid")

    @field_validator("username")
    @classmethod
    def username_must_not_be_blank(cls, value: str) -> str:
        normalized = value.strip()
        if not normalized:
            raise ValueError("Username cannot be blank.")
        return normalized


# Schema for reading/returning a user(includes id)
class User(UserBase):
    id: int
    model_config = ConfigDict(from_attributes=True)
