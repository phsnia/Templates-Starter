from httpx import AsyncClient


async def test_create_user(client: AsyncClient) -> None:
    response = await client.post("/users", json={"email": "alice@example.com", "full_name": "Alice"})
    assert response.status_code == 201
    data = response.json()
    assert data["email"] == "alice@example.com"
    assert data["id"] > 0


async def test_get_user(client: AsyncClient) -> None:
    create = await client.post("/users", json={"email": "bob@example.com", "full_name": "Bob"})
    user_id = create.json()["id"]
    response = await client.get(f"/users/{user_id}")
    assert response.status_code == 200
    assert response.json()["full_name"] == "Bob"


async def test_list_users(client: AsyncClient) -> None:
    await client.post("/users", json={"email": "carol@example.com", "full_name": "Carol"})
    response = await client.get("/users")
    assert response.status_code == 200
    assert isinstance(response.json(), list)


async def test_get_user_not_found(client: AsyncClient) -> None:
    response = await client.get("/users/999999")
    assert response.status_code == 404
