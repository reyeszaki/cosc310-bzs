import json

import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.api import dependencies
from app.api.routers import cart_routers
from app.repository.cart_repo import CartRepository
from app.repository.menu_repo import MenuRepository
from app.repository.orders_repo import OrderRepository
from app.repository.restaurant_repo import RestaurantRepository
from app.repository.users_repo import UserRepository
from app.services.cart_service import CartService
from app.services.menu_service import MenuService
from app.services.orders_service import OrderService


@pytest.fixture
def setup_checkout(tmp_path, monkeypatch):
    monkeypatch.setattr(dependencies.user_service, "repository", UserRepository(tmp_path / "users.json"))
    monkeypatch.setattr(dependencies.user_service, "_sessions", {})
    (tmp_path / "restaurants.json").write_text(json.dumps([
        {"id": 1, "name": "Cafe", "cuisine": "Cafe", "address": "1 St", "is_open": True},
    ]))
    (tmp_path / "menu.json").write_text(json.dumps([
        {"id": 1, "restaurant_id": 1, "name": "Tea", "description": "Tea",
         "price": 3.10, "category": "drinks", "is_available": True},
    ]))
    restaurants = RestaurantRepository(tmp_path / "restaurants.json")
    menu_repo = MenuRepository(tmp_path / "menu.json")
    cart_repo = CartRepository(tmp_path / "carts.json")
    order_repo = OrderRepository(tmp_path / "orders.json")

    orders = OrderService(order_repo)
    carts = CartService(
        cart_repo,
        MenuService(menu_repo, restaurants),
        dependencies.user_service.require_active,
        restaurants,
        orders.find_checkout_order,
    )
    monkeypatch.setattr(cart_routers, "cart_service", carts)
    monkeypatch.setattr(dependencies, "order_service", orders)

    with TestClient(app) as test_client:
        headers = sign_up_and_sign_in(test_client, "Ana", "ana@example.ca")
        assert test_client.put("/users/me", headers=headers, json={"address": "12 Home St"}).status_code == 200
        assert test_client.post(
            "/cart/items", headers=headers, json={"restaurant_id": 1, "menu_item_id": 1, "quantity": 2}
        ).status_code == 201
        yield test_client, tmp_path, headers, carts, orders, menu_repo, cart_repo, order_repo


def sign_up_and_sign_in(client, name, email):
    credentials = {"email": email, "password": "secret123"}
    assert client.post("/users", json={
        "name": name, "last_name": "Lee", **credentials,
    }).status_code == 201
    response = client.post("/auth/login", json=credentials)
    assert response.status_code == 200
    return {"Authorization": "Bearer " + response.json()["access_token"]}


@pytest.fixture
def second_customer_headers(setup_checkout):
    client, *_ = setup_checkout
    return sign_up_and_sign_in(client, "Bob", "bob@example.ca")
