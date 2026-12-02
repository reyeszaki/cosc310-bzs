import json

import pytest

from app.api import dependencies
from app.repository.orders_repo import OrderRepository
from app.services.orders_service import OrderService
from tests.checkout_fixtures import second_customer_headers, setup_checkout


def test_checkout_saves_and_clears_cart(setup_checkout):
    client, folder, headers, carts, orders, _, cart_repo, order_repo = setup_checkout
    response = client.post("/checkout", headers=headers)
    assert response.status_code == 201
    order = response.json()
    assert order["total"] == 6.20
    assert order["status"] == "Placed"
    assert order["delivery_address"] == "12 Home St"
    assert cart_repo.get_by_customer(1)["items"] == []
    assert client.get("/orders", headers=headers).json() == [order]
    assert client.get(f"/orders/{order['id']}", headers=headers).json() == order
    fresh = OrderService(OrderRepository(folder / "orders.json"))
    assert fresh.get_order(1, order["id"]).model_dump() == order
    assert len(order_repo.get_all()) == 1


def test_checkout_rejects_empty_cart(setup_checkout):
    client, _, headers, carts, _, _, _, order_repo = setup_checkout
    carts.clear_cart(1)

    assert client.post("/checkout", headers=headers).status_code == 409
    assert order_repo.get_all() == []


def test_checkout_uses_current_price(setup_checkout):
    client, _, headers, _, _, menu_repo, _, _ = setup_checkout
    items = menu_repo.get_all()
    items[0]["price"] = 4.25
    menu_repo.save(items)

    assert client.post("/checkout", headers=headers).json()["total"] == 8.50


def test_menu_price_changes_do_not_reprice_saved_order(setup_checkout):
    client, _, headers, _, _, menu_repo, _, _ = setup_checkout
    order = client.post("/checkout", headers=headers).json()
    items = menu_repo.get_all()
    items[0]["price"] = 9.00
    menu_repo.save(items)

    saved = client.get(f"/orders/{order['id']}", headers=headers).json()

    assert saved["total"] == order["total"]


def test_menu_rename_does_not_rewrite_saved_item_name(setup_checkout):
    client, _, headers, _, _, menu_repo, _, _ = setup_checkout
    order = client.post("/checkout", headers=headers).json()
    items = menu_repo.get_all()
    items[0]["name"] = "New Tea"
    menu_repo.save(items)

    saved = client.get(f"/orders/{order['id']}", headers=headers).json()

    assert saved["items"][0]["name"] == "Tea"


def test_address_changes_do_not_rewrite_saved_order(setup_checkout):
    client, _, headers, _, _, _, _, _ = setup_checkout
    order = client.post("/checkout", headers=headers).json()
    assert client.put("/users/me", headers=headers, json={"address": "New Address"}).status_code == 200

    saved = client.get(f"/orders/{order['id']}", headers=headers).json()

    assert saved["delivery_address"] == "12 Home St"


def test_restaurant_rename_does_not_rewrite_saved_order_name(setup_checkout):
    client, folder, headers, _, _, _, _, _ = setup_checkout
    placed = client.post("/checkout", headers=headers)
    assert placed.status_code == 201
    order_id = placed.json()["id"]
    restaurant_file = folder / "restaurants.json"
    restaurants = json.loads(restaurant_file.read_text())
    restaurants[0]["name"] = "Renamed Cafe"
    restaurant_file.write_text(json.dumps(restaurants))

    order = client.get(f"/orders/{order_id}", headers=headers).json()

    assert order["restaurant_name"] == "Cafe"


def test_removed_restaurant_keeps_its_name_in_order_history(setup_checkout):
    client, folder, headers, _, _, _, _, _ = setup_checkout
    placed = client.post("/checkout", headers=headers)
    assert placed.status_code == 201
    (folder / "restaurants.json").write_text("[]")

    history = client.get("/orders", headers=headers).json()

    assert history[0]["restaurant_name"] == "Cafe"


def test_older_order_without_restaurant_name_keeps_its_restaurant_id(setup_checkout):
    client, folder, headers, _, _, _, _, order_repo = setup_checkout
    placed = client.post("/checkout", headers=headers)
    assert placed.status_code == 201
    orders = order_repo.get_all()
    del orders[0]["restaurant_name"]
    (folder / "orders.json").write_text(json.dumps(orders))

    response = client.get("/orders", headers=headers)

    assert response.status_code == 200
    assert response.json()[0]["restaurant_name"] is None
    assert response.json()[0]["restaurant_id"] == 1


def test_unavailable_item_leaves_cart_unchanged(setup_checkout):
    client, folder, headers, carts, orders, menu_repo, _, order_repo = setup_checkout
    original = (folder / "carts.json").read_text()
    items = menu_repo.get_all()
    items[0]["is_available"] = False
    menu_repo.save(items)
    assert client.post("/checkout", headers=headers).status_code == 409
    assert (folder / "carts.json").read_text() == original
    assert order_repo.get_all() == []


def test_checkout_rejects_closed_restaurant(setup_checkout):
    client, folder, headers, _, _, _, _, order_repo = setup_checkout
    restaurants = json.loads((folder / "restaurants.json").read_text())
    restaurants[0]["is_open"] = False
    (folder / "restaurants.json").write_text(json.dumps(restaurants))

    assert client.post("/checkout", headers=headers).status_code == 409
    assert order_repo.get_all() == []


def test_checkout_rejects_deleted_menu_item(setup_checkout):
    client, _, headers, _, _, menu_repo, cart_repo, order_repo = setup_checkout
    menu_repo.save([])

    assert client.post("/checkout", headers=headers).status_code == 404
    assert len(cart_repo.get_by_customer(1)["items"]) == 1
    assert order_repo.get_all() == []


def test_checkout_rejects_missing_address(setup_checkout):
    client, _, headers, _, _, _, _, order_repo = setup_checkout
    dependencies.user_service.repository.update(1, {"address": " "})

    assert client.post("/checkout", headers=headers).status_code == 409
    assert order_repo.get_all() == []


def test_checkout_rejects_invalid_quantity(setup_checkout):
    client, _, headers, _, _, _, cart_repo, order_repo = setup_checkout
    cart = cart_repo.get_by_customer(1)
    cart["items"][0]["quantity"] = 0
    cart_repo.save(cart)

    assert client.post("/checkout", headers=headers).status_code == 409
    assert order_repo.get_all() == []


def test_checkout_requires_authentication(setup_checkout):
    client, *_ = setup_checkout

    assert client.post("/checkout").status_code == 401


def test_order_history_requires_authentication(setup_checkout):
    client, *_ = setup_checkout

    assert client.get("/orders").status_code == 401


def test_customer_cannot_read_another_customers_orders(setup_checkout, second_customer_headers):
    client, _, headers, _, _, _, _, _ = setup_checkout
    order = client.post("/checkout", headers=headers).json()

    assert client.get("/orders", headers=second_customer_headers).json() == []
    assert client.get(f"/orders/{order['id']}", headers=second_customer_headers).status_code == 404


def test_checkout_rejects_non_customer_role(setup_checkout):
    client, _, headers, _, _, _, _, _ = setup_checkout
    dependencies.user_service.repository.update(1, {"role": "owner"})

    assert client.post("/checkout", headers=headers).status_code == 403


def test_checkout_rejects_inactive_customer(setup_checkout):
    client, _, headers, _, _, _, _, _ = setup_checkout
    dependencies.user_service.repository.update(1, {"is_active": False})

    assert client.post("/checkout", headers=headers).status_code == 401


def test_get_saved_cart_does_not_create_or_change_storage(setup_checkout, second_customer_headers):
    client, folder, headers, carts, orders, _, _, _ = setup_checkout
    original = (folder / 'carts.json').read_text()
    saved = carts.get_saved_cart(1)
    assert saved['items'] == [{'menu_item_id': 1, 'quantity': 2}]
    assert carts.get_saved_cart(2) is None
    assert (folder / 'carts.json').read_text() == original


def test_get_saved_cart_rejects_inactive_customer(setup_checkout):
    client, folder, headers, carts, orders, _, _, _ = setup_checkout
    original = (folder / 'carts.json').read_text()
    dependencies.user_service.repository.update(1, {'is_active': False})
    with pytest.raises(PermissionError):
        carts.get_saved_cart(1)
    assert (folder / 'carts.json').read_text() == original


def test_checkout_uses_cart_service_without_repository_access(setup_checkout):
    from app.services.checkout_service import CheckoutService

    client, folder, headers, carts, orders, _, _, _ = setup_checkout
    saved = carts.get_saved_cart(1)

    class SampleCartService:
        # Only expose the methods checkout needs, not a cart repository.
        def __init__(self):
            self.cleared = False

        def get_saved_cart(self, customer_id):
            assert customer_id == 1
            return saved

        def clear_cart(self, customer_id):
            assert customer_id == 1
            self.cleared = True

    sample_carts = SampleCartService()
    service = CheckoutService(
        dependencies.user_service, sample_carts, carts.menu_service,
        carts.restaurant_repo, orders,
    )
    order = service.checkout(1)
    assert order.total == 6.20
    assert sample_carts.cleared is True
    assert len(orders.repository.get_all()) == 1


def test_checkout_uses_updated_cart_quantity(setup_checkout):
    client, folder, headers, carts, orders, menu_repo, cart_repo, order_repo = setup_checkout

    # The setup starts with two teas priced at $3.10 each.
    response = client.post(
        "/cart/items",
        headers=headers,
        json={
            "restaurant_id": 1,
            "menu_item_id": 1,
            "quantity": 1,
        },
    )
    assert response.status_code == 201
    assert response.json()["items"][0]["quantity"] == 3

    # Change the quantity before checking out.
    response = client.patch(
        "/cart/items/1",
        headers=headers,
        json={"quantity": 4},
    )
    assert response.status_code == 200

    response = client.post("/checkout", headers=headers)
    assert response.status_code == 201

    order = response.json()
    assert order["customer_id"] == 1
    assert order["items"][0]["quantity"] == 4
    assert order["total"] == 12.40
    assert order["status"] == "Placed"

    # Confirm the order is saved and the cart is empty.
    saved_order = order_repo.get_by_id(order["id"])
    assert saved_order["total"] == 12.40
    assert saved_order["items"][0]["quantity"] == 4
    assert cart_repo.get_by_customer(1)["items"] == []
