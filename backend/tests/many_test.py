import os

import pytest
from fastapi.testclient import TestClient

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


# INTEGRATION: Creates a user and checks email in response (lowkey close to smoke test)
def test_create_user(client):
    user_data = {
        "email": "user@gmail.com",
        "username": "naia-created",
        "picture": None,
        "password": "password",
    }
    response = client.post("/users/", json=user_data)
    assert response.status_code == 200
    data = response.json()
    assert data["email"] == user_data["email"]


# INTEGRATION TEST - Creates user and lists users to check list isn't empty
def test_read_users(client):
    # 1. Create user
    response = client.post(
        "/users/",
        json={
            "email": "read-user@example.com",
            "username": "read-user",
            "picture": None,
            "password": "password",
        },
    )
    assert response.status_code == 200

    # 2. Get list of users
    response = client.get("/users/")
    assert response.status_code == 200

    # 3. Check its not empty
    data = response.json()
    assert isinstance(data, list)
    assert len(data) > 0


# INTEGRATION TEST: User creation, login, post and logout
def test_api_profile_update(client):
    # 1. Creates a user
    response = client.post(
        "/users/",
        json={
            "email": "naia@example.com",
            "username": "naia",
            "picture": None,
            "password": "password",
        },
    )
    assert response.status_code == 200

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
    monkeypatch.setattr(
        "backend.routers.auth.create_client",
        lambda url, key: FakeSupabase(),
    )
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


# INTEGRATION TEST - Creates a user, changes the email and checks the username stayed the same
def test_update_user(client):
    # 1. Create user
    user_data = {
        "email": "user@gmail.com",
        "username": "update-user",
        "picture": None,
        "password": "password",
    }
    response = client.post("/users/", json=user_data)
    assert response.status_code == 200

    # Get the user ID from the response
    user_id = response.json()["id"]

    # 2. Update user email
    updated_user_data = {"email": "updated_user@gmail.com"}
    response = client.put(f"/users/{user_id}", json=updated_user_data)
    assert response.status_code == 200

    # 3. Check email changed and username stays the same
    data = response.json()
    assert data["email"] == updated_user_data["email"]
    assert data["username"] == user_data["username"]


# INTEGRATION TEST - Creates and then deletes a user
def test_delete_user(client):
    # 1. Create user
    user_data = {
        "email": "user@gmail.com",
        "username": "delete-user",
        "picture": None,
        "password": "password",
    }
    response = client.post("/users/", json=user_data)
    assert response.status_code == 200

    # Get the user ID from the response
    user_id = response.json()["id"]

    # 2. Delete the user
    response = client.delete(f"/users/{user_id}")
    assert response.status_code == 200


# INTEGRATION - full blog workflow
def test_blog_crud(client):
    # 1. Create new user
    client.post(
        "/users/",
        json={
            "email": "leire@example.com",
            "username": "leire",
            "password": "password",
        },
    )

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



# INPUT VALIDATION TEST - Check that user creation fails with missing fields or extra fields
def test_create_user_validation(client):
    ok = {"email": "naia@example.com", "username": "naia", "password":"password"}

    assert client.post("/users/", json={"email": ok["email"], "username":"x"}).status_code == 422  # no password
    assert client.post("/users/", json={"email": ok["email"], "password":"x"}).status_code == 422  # no username
    assert client.post("/users/", json={"email": ok["email"], "username": ok["username"], "password": ok["password"], "is_admin": True}).status_code == 422  # extra field

    assert client.post("/users/", json=ok).status_code == 200 

# INPUT VALIDATION TEST - Protected routes need login
def test_validation_protected_route_needs_login(client):
    client.post("/api/auth/logout")
    assert client.get("/api/me").status_code == 401
    assert client.post("/blogs/", json={"title": "t", "text": "x"}).status_code == 401