from httpx import AsyncClient


async def _product(client: AsyncClient, sku: str = "SKU-1") -> str:
    r = await client.post("/products", json={"sku": sku, "name": "Beans", "price": "12.50"})
    assert r.status_code == 201
    return r.json()["id"]


async def _warehouse(client: AsyncClient, code: str = "WH-1") -> str:
    r = await client.post("/warehouses", json={"name": "Main", "code": code})
    assert r.status_code == 201
    return r.json()["id"]


async def test_product_crud_and_defaults(client: AsyncClient) -> None:
    product_id = await _product(client)
    data = (await client.get(f"/products/{product_id}")).json()
    assert data["price"] == "12.50"
    assert data["is_active"] is True
    assert data["created_at"] is not None
    assert len((await client.get("/products")).json()) == 1


async def test_product_duplicate_sku_and_validation(client: AsyncClient) -> None:
    assert (await client.post("/products", json={"sku": "D", "name": "x"})).status_code == 201
    assert (await client.post("/products", json={"sku": "D", "name": "y"})).status_code == 409


async def test_product_negative_price_rejected(client: AsyncClient) -> None:
    r = await client.post("/products", json={"sku": "N", "name": "x", "price": "-1"})
    assert r.status_code == 422


async def test_not_found(client: AsyncClient) -> None:
    for path in ("products", "warehouses", "inventory", "stock-movements"):
        assert (await client.get(f"/{path}/nope")).status_code == 404


async def test_warehouse_duplicate_code(client: AsyncClient) -> None:
    await _warehouse(client, "DUP")
    assert (
        await client.post("/warehouses", json={"name": "Other", "code": "DUP"})
    ).status_code == 409


async def test_inventory_create_filter_and_conflict(client: AsyncClient) -> None:
    p, w = await _product(client), await _warehouse(client)
    body = {"product_id": p, "warehouse_id": w, "quantity": 10, "reserved_quantity": 2}
    r = await client.post("/inventory", json=body)
    assert r.status_code == 201
    assert len((await client.get("/inventory", params={"product_id": p})).json()) == 1
    assert (await client.get("/inventory", params={"product_id": "other"})).json() == []
    assert (await client.post("/inventory", json=body)).status_code == 409


async def test_inventory_rejects_bad_input(client: AsyncClient) -> None:
    p, w = await _product(client), await _warehouse(client)
    over = {"product_id": p, "warehouse_id": w, "quantity": 1, "reserved_quantity": 2}
    assert (await client.post("/inventory", json=over)).status_code == 422
    missing = {"product_id": "ghost", "warehouse_id": w, "quantity": 1}
    assert (await client.post("/inventory", json=missing)).status_code == 404


async def test_stock_movement(client: AsyncClient) -> None:
    p, w = await _product(client), await _warehouse(client)
    body = {"product_id": p, "warehouse_id": w, "type": "IN", "quantity": 5, "note": "first"}
    r = await client.post("/stock-movements", json=body)
    assert r.status_code == 201
    assert r.json()["type"] == "IN"
    listed = await client.get("/stock-movements", params={"warehouse_id": w})
    assert len(listed.json()) == 1
    assert (await client.post("/stock-movements", json={**body, "quantity": 0})).status_code == 422
    assert (await client.post("/stock-movements", json={**body, "type": "BAD"})).status_code == 422
    ghost = {**body, "warehouse_id": "ghost"}
    assert (await client.post("/stock-movements", json=ghost)).status_code == 404
