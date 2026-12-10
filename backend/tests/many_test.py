import os
from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient
from supabase import AuthApiError

from backend.services import storage, image_processing


@pytest.fixture(scope="module")
def client(tmp_path_factory):
    database_path = tmp_path_factory.mktemp("database") / "test.db"
    previous_database_url = os.environ.get("DATABASE_URL")
    os.environ["DATABASE_URL"] = f"sqlite:///{database_path}"

    try:
        from backend.main import app

        with TestClient(app) as test_client:
            yield test_client
    finally:
        if previous_database_url is None:
            os.environ.pop("DATABASE_URL", None)
        else:
            os.environ["DATABASE_URL"] = previous_database_url


# Fake Supabase Auth: accepts the password "password" and never sends emails
class FakeAuth:
    def sign_up(self, credentials):
        return SimpleNamespace(user=SimpleNamespace(id=f"auth-{credentials['email']}"))

    def sign_in_with_password(self, credentials):
        if credentials["password"] != "password":
            raise AuthApiError("Invalid login credentials", 400, "invalid_credentials")


@pytest.fixture(autouse=True)
def fake_supabase_auth(monkeypatch):
    monkeypatch.setattr(
        "backend.routers.auth.auth_client",
        lambda: SimpleNamespace(auth=FakeAuth()),
    )
    admin = SimpleNamespace(
        update_user_by_id=lambda uid, attrs: None,
        delete_user=lambda uid: None,
    )
    monkeypatch.setattr(
        storage,
        "supabase",
        lambda: SimpleNamespace(auth=SimpleNamespace(admin=admin)),
    )


# Creates a user directly in the test database (users normally come from /api/auth/register)
def make_user(username, email):
    from backend import models
    from backend.database import SessionLocal

    with SessionLocal() as db:
        db.add(models.User(username=username, email=email, auth_id=f"auth-{username}"))
        db.commit()


# SMOKE TEST
def test_read_root(client):
    response = client.get("/api/health")
    assert response.status_code == 200
    assert response.json() == {"message": "App is running"}


# UNIT TEST - Test metadata clears from image
def test_clear_metadata():
    with pytest.raises(ValueError):
        image_processing.clear_all_metadata(b"not an image")
    with pytest.raises(ValueError):
        image_processing.clear_all_metadata(b"x" * (image_processing.MAX_SIZE + 1))

# UNIT TEST - Image uses the path from URL to delete images
def test_delete_image_url(monkeypatch):
    removed = []

    class FakeSupabase:
        def __init__(self):
            self.storage = self

        def from_(self, bucket):
            return self
        
        def remove(self, paths):
            removed.extend(paths)
    
    monkeypatch.setattr(storage, "supabase", lambda: FakeSupabase())

    storage.delete_image("user_pictures", "https://x.test/public/user_pictures/ex.png?t=1")
    storage.delete_image("user_pictures", None)
    storage.delete_image("user_pictures", "https://x.test/other/ex.png")  # other bucket
    assert removed == ["ex.png"]


# INTEGRATION TEST: User creation, login, post and logout
def test_api_profile_update(client):
    # 1. Creates a user
    make_user("naia", "naia@example.com")

    # 2. Logs in
    login_response = client.post(
        "/api/auth/login",
        data={"username": "naia", "password": "password"},
    )
    assert login_response.status_code == 200

    response = client.get("/api/me")
    assert response.status_code == 200
    assert response.json()["email"] == "naia@example.com"

    # 3. Edit the profile
    response = client.patch(
        "/api/me",
        json={
            "email": "naia-updated@example.com",
            "username": "naia-updated",
        },
    )
    assert response.status_code == 200
    assert response.json()["email"] == "naia-updated@example.com"
    assert response.json()["username"] == "naia-updated"

    # 4. Post a blog entry
    entry_response = client.post(
        "/api/entries",
        json={"title": "First entry", "text": "Written in React"},
    )
    assert entry_response.status_code == 201
    assert entry_response.json()["title"] == "First entry"

    # 5. Try to do another post in same day(should fail)
    duplicate_entry_response = client.post(
        "/api/entries",
        json={"title": "Second entry", "text": "Same day"},
    )
    assert duplicate_entry_response.status_code == 409  

    # 6. Logs out
    logout_response = client.post("/api/auth/logout")
    assert logout_response.status_code == 200
    assert client.get("/api/me").status_code == 401

    # Keep the shared client authenticated for the CRUD tests below.
    client.post(
        "/api/auth/login",
        data={"username": "naia-updated", "password": "password"},
    )


# INTEGRATION TEST: Check that user is correctly created with supabase + image
def test_api_registration(client, monkeypatch):
    # Create fake Supabase picture bucket
    class FakeBucket:
        def upload(self, path, image, file_options):
            self.uploaded_path = path

        def get_public_url(self, path):
            return f"https://example.test/user_pictures/{path}"

    # Create fake Supabase
    class FakeSupabase:
        def __init__(self):
            self.storage = self

        def from_(self, bucket):
            assert bucket == "user_pictures"
            return FakeBucket()

    monkeypatch.setenv("SUPABASE_URL", "https://example.test")  # check supabase URL
    monkeypatch.setenv("SUPABASE_SERVICE_ROLE_KEY", "test-key")  # check supabase service role key
    
    # 1. Connect fake Supabase
    monkeypatch.setattr(storage, "supabase", lambda: FakeSupabase())
    # 2. Fake processed image
    monkeypatch.setattr(
        "backend.routers.auth.process_image",
        lambda image: b"processed-png",
    )

    # 3. Register a user
    response = client.post(
        "/api/auth/register",
        data={
            "email": "aretx@example.com",
            "username": "aretx",
            "password": "password",
        },
        files={"picture": ("avatar.jpg", b"image-bytes", "image/jpeg")},
    )

    assert response.status_code == 201
    assert response.json()["username"] == "aretx"
    assert response.json()["picture"].startswith("https://example.test/")


# INTEGRATION - full blog workflow
def test_blog_crud(client):
    # 1. Create new user
    make_user("leire", "leire@example.com")

    # 2. User logs in
    client.post(
        "/api/auth/login",
        data={"username": "leire", "password": "password"},
    )

    # 3. User posts blog
    response = client.post(
        "/blogs/",
        json={"title": "First title", "text": "Blog body"},
    )
    assert response.status_code == 200

    # 4. Get and check blog
    blog_id = response.json()["id"]
    response = client.get(f"/blogs/{blog_id}")
    assert response.status_code == 200
    assert response.json()["text"] == "Blog body"

    # 5. Updates blog title
    response = client.put(
        f"/blogs/{blog_id}",
        json={"title": "Updated title"},
    )
    assert response.status_code == 200
    assert response.json()["title"] == "Updated title"
    assert response.json()["text"] == "Blog body"

    # 6. Deletes blog
    response = client.delete(f"/blogs/{blog_id}")
    assert response.status_code == 200



# INPUT VALIDATION TEST - Protected routes need login
def test_validation_protected_route_needs_login(client):
    client.post("/api/auth/logout")
    assert client.get("/api/me").status_code == 401
    assert client.post("/blogs/", json={"title": "t", "text": "x"}).status_code == 401