"""
Accounts: the first sign-up becomes superadmin, and only the superadmin creates users and sets passwords.
"""


async def test_first_user_is_superadmin(stack, admin):
    assert admin["user"]["is_superadmin"] and admin["user"]["role"] == "admin"


async def test_superadmin_creates_user_and_resets_password(stack, admin):
    async with stack.client(admin["token"]) as c:
        created = await c.post("/api/admin/users", json={"email": "New@Example.com", "password": "first-pass", "role": "power_user"})
        assert created.status_code == 200 and created.json()["role"] == "power_user"
        assert (await c.post("/api/admin/users", json={"email": "new@example.com", "password": "first-pass"})).status_code == 409
        assert (await c.post("/api/admin/users", json={"email": "x@example.com", "password": "short"})).status_code == 422
        uid = created.json()["id"]
        assert (await c.patch(f"/api/admin/users/{uid}", json={"password": "second-pass"})).status_code == 200
    async with stack.client() as c:
        assert (await c.post("/api/auth/login", json={"email": "new@example.com", "password": "first-pass"})).status_code == 401
        assert (await c.post("/api/auth/login", json={"email": "new@example.com", "password": "second-pass"})).status_code == 200


async def test_plain_admin_cannot_create_users(stack, admin):
    async with stack.client(admin["token"]) as c:
        made = (await c.post("/api/admin/users", json={"email": "admin2@example.com", "password": "admin-pass", "role": "admin"})).json()
    async with stack.client() as c:
        token = (await c.post("/api/auth/login", json={"email": "admin2@example.com", "password": "admin-pass"})).json()["token"]
    async with stack.client(token) as c:
        assert (await c.post("/api/admin/users", json={"email": "y@example.com", "password": "whatever1"})).status_code == 403
        assert (await c.patch(f"/api/admin/users/{made['id']}", json={"password": "whatever1"})).status_code == 403


async def test_language_preference(stack, user):
    async with stack.client(user["token"]) as c:
        assert (await c.patch("/api/auth/me", json={"language": "de"})).json()["preferences"]["language"] == "de"
        assert (await c.patch("/api/auth/me", json={"language": "fr"})).status_code == 400
        await c.patch("/api/auth/me", json={"language": None})
