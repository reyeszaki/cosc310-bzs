import errno
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from threading import Barrier

import pytest

from app.api import dependencies
from app.repository.cart_repo import CartRepository
from app.repository.orders_repo import OrderRepository
from app.services.orders_service import OrderService
from tests.checkout_fixtures import second_customer_headers, setup_checkout


def fail_clear(customer_id):
    raise OSError("Cannot clear cart")


def test_failed_save_keeps_cart(setup_checkout, monkeypatch):
    client, folder, headers, carts, orders, _, _, order_repo = setup_checkout
    original = (folder / "carts.json").read_text()

    def fail_save(fields):
        raise OSError("Disk full")

    monkeypatch.setattr(order_repo, "create", fail_save)
    assert client.post("/checkout", headers=headers).status_code == 500
    assert (folder / "carts.json").read_text() == original
    assert order_repo.get_all() == []


def test_clear_failure_keeps_saved_order(setup_checkout, monkeypatch):
    client, folder, headers, carts, orders, _, cart_repo, order_repo = setup_checkout

    monkeypatch.setattr(carts, "clear_cart", fail_clear)
    assert client.post("/checkout", headers=headers).status_code == 500
    assert len(order_repo.get_all()) == 1
    assert len(cart_repo.get_by_customer(1)["items"]) == 1


@pytest.mark.parametrize("legacy_cart", [False, True], ids=["versioned-cart", "legacy-cart"])
def test_checkout_retry_finishes_clear_for_the_saved_order(setup_checkout, monkeypatch, legacy_cart):
    client, folder, headers, carts, _, _, _, order_repo = setup_checkout

    if legacy_cart:
        cart = carts.cart_repo.get_by_customer(1)
        del cart["checkout_id"]
        carts.cart_repo.save(cart)

    with monkeypatch.context() as failure:
        failure.setattr(carts, "clear_cart", fail_clear)
        assert client.post("/checkout", headers=headers).status_code == 500

    saved_id = order_repo.get_all()[0]["id"]
    # Reopen both repositories to exercise recovery from persisted data.
    carts.cart_repo = CartRepository(folder / "carts.json")
    monkeypatch.setattr(dependencies, "order_service", OrderService(OrderRepository(folder / "orders.json")))

    response = client.post("/checkout", headers=headers)

    assert response.status_code == 201
    assert response.json()["id"] == saved_id
    assert len(order_repo.get_all()) == 1
    assert carts.cart_repo.get_by_customer(1)["items"] == []


def test_checkout_concurrent_requests_create_one_order_for_the_same_cart(setup_checkout):
    client, _, headers, _, _, _, _, order_repo = setup_checkout
    start = Barrier(2, timeout=5)

    def checkout():
        start.wait()
        return client.post("/checkout", headers=headers)

    with ThreadPoolExecutor(max_workers=2) as workers:
        first = workers.submit(checkout)
        second = workers.submit(checkout)
        statuses = [first.result().status_code, second.result().status_code]

    assert sorted(statuses) == [201, 409]
    assert len(order_repo.get_all()) == 1


def test_checkout_concurrent_customers_each_keep_their_order(setup_checkout, second_customer_headers):
    client, _, headers, _, _, _, _, order_repo = setup_checkout
    assert client.put("/users/me", headers=second_customer_headers, json={"address": "22 Home St"}).status_code == 200
    assert client.post("/cart/items", headers=second_customer_headers, json={
        "restaurant_id": 1, "menu_item_id": 1, "quantity": 1,
    }).status_code == 201
    start = Barrier(2, timeout=5)

    def checkout(customer_headers):
        start.wait()
        return client.post("/checkout", headers=customer_headers)

    with ThreadPoolExecutor(max_workers=2) as workers:
        first = workers.submit(checkout, headers)
        second = workers.submit(checkout, second_customer_headers)
        responses = [first.result(), second.result()]

    assert [response.status_code for response in responses] == [201, 201]
    saved_orders = order_repo.get_all()
    assert len(saved_orders) == 2
    assert {order["customer_id"] for order in saved_orders} == {1, 2}
    assert len({order["id"] for order in saved_orders}) == 2


def test_cart_edit_cannot_change_items_from_an_already_saved_order(setup_checkout, monkeypatch):
    client, _, headers, carts, _, _, cart_repo, _ = setup_checkout

    monkeypatch.setattr(carts, "clear_cart", fail_clear)
    assert client.post("/checkout", headers=headers).status_code == 500
    saved_cart = cart_repo.get_by_customer(1)

    response = client.patch("/cart/items/1", headers=headers, json={"quantity": 3})

    assert response.status_code == 409
    assert cart_repo.get_by_customer(1) == saved_cart


def test_checkout_allows_a_new_cart_with_the_same_items(setup_checkout):
    client, _, headers, _, _, _, _, order_repo = setup_checkout
    first = client.post("/checkout", headers=headers)
    assert first.status_code == 201
    assert client.post("/cart/items", headers=headers, json={
        "restaurant_id": 1, "menu_item_id": 1, "quantity": 2,
    }).status_code == 201

    second = client.post("/checkout", headers=headers)

    assert second.status_code == 201
    assert second.json()["id"] != first.json()["id"]
    assert len(order_repo.get_all()) == 2


def test_checkout_reports_order_file_permission_failure_as_server_error(
    setup_checkout, monkeypatch,
):
    client, folder, headers, _, _, _, _, _ = setup_checkout
    replace = Path.replace

    def fail_order_replace(path, target):
        if target == folder / "orders.json":
            raise PermissionError(errno.EACCES, "Permission denied", target)
        return replace(path, target)

    monkeypatch.setattr(Path, "replace", fail_order_replace)

    response = client.post("/checkout", headers=headers)

    assert response.status_code == 500
    assert response.json()["detail"] == "Could not finish checkout. Check your orders or retry checkout."


def test_checkout_retry_preserves_replacement_cart(setup_checkout):
    client, _, headers, _, _, _, cart_repo, order_repo = setup_checkout
    checkout_id = client.get("/cart", headers=headers).json()["checkout_id"]
    route = f"/checkout?checkout_id={checkout_id}"
    placed = client.post(route, headers=headers)
    assert placed.status_code == 201
    assert client.post("/cart/items", headers=headers, json={
        "restaurant_id": 1, "menu_item_id": 1, "quantity": 1,
    }).status_code == 201
    replacement = cart_repo.get_by_customer(1)

    retry = client.post(route, headers=headers)

    assert retry.status_code == 201
    assert retry.json()["id"] == placed.json()["id"]
    assert cart_repo.get_by_customer(1) == replacement
    assert len(order_repo.get_all()) == 1


def test_checkout_rejects_an_outdated_cart_version(setup_checkout):
    client, _, headers, _, _, _, cart_repo, order_repo = setup_checkout
    checkout_id = client.get("/cart", headers=headers).json()["checkout_id"]
    assert client.patch("/cart/items/1", headers=headers, json={"quantity": 3}).status_code == 200
    updated = cart_repo.get_by_customer(1)

    response = client.post(f"/checkout?checkout_id={checkout_id}", headers=headers)

    assert response.status_code == 409
    assert cart_repo.get_by_customer(1) == updated
    assert order_repo.get_all() == []
