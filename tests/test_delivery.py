from concurrent.futures import ThreadPoolExecutor
import json
from threading import Barrier, Event

import pytest
from fastapi.testclient import TestClient

from app.api import dependencies
from app.api.routers import delivery_routers
from app.main import app
from app.repository.delivery_repo import DeliveryRepository
from app.repository.orders_repo import OrderRepository
from app.repository.restaurant_repo import RestaurantRepository
from app.repository.users_repo import UserRepository
from app.services.delivery_service import DeliveryService
from app.services.orders_service import OrderService
from app.services.restaurant_service import RestaurantService


def _auth_header(client: TestClient, email: str, password: str = "secret123") -> dict[str, str]:
    res = client.post("/auth/login", json={"email": email, "password": password})
    assert res.status_code == 200
    return {"Authorization": f"Bearer {res.json()['access_token']}"}


@pytest.fixture
def delivery_env(tmp_path, monkeypatch):
    users_repo = UserRepository(tmp_path / "users.json")
    restaurants_repo = RestaurantRepository(tmp_path / "restaurants.json")
    orders_repo = OrderRepository(tmp_path / "orders.json")
    deliveries_repo = DeliveryRepository(tmp_path / "deliveries.json")

    restaurants_repo.data_path.write_text(json.dumps([
        {
            "id": 1,
            "name": "Ramen Spot",
            "cuisine": "Japanese",
            "address": "1 Main St",
            "is_open": True,
            "owner_id": 2,
        },
        {
            "id": 2,
            "name": "Other Kitchen",
            "cuisine": "Thai",
            "address": "99 Side Rd",
            "is_open": True,
            "owner_id": 5,
        },
    ]))

    orders_repo.data_path.write_text(json.dumps([
        {
            "id": 10,
            "customer_id": 1,
            "checkout_id": "chk-ready",
            "restaurant_id": 1,
            "restaurant_name": "Ramen Spot",
            "delivery_address": "10 Home Ave",
            "items": [
                {
                    "menu_item_id": 1,
                    "name": "Tonkotsu Ramen",
                    "unit_price": 14.50,
                    "quantity": 1,
                    "line_total": 14.50,
                }
            ],
            "total": 14.50,
            "status": "Ready",
            "created_at": "2026-12-03T00:00:00+00:00",
        },
        {
            "id": 11,
            "customer_id": 1,
            "checkout_id": "chk-placed",
            "restaurant_id": 1,
            "restaurant_name": "Ramen Spot",
            "delivery_address": "10 Home Ave",
            "items": [
                {
                    "menu_item_id": 2,
                    "name": "Gyoza",
                    "unit_price": 6.00,
                    "quantity": 2,
                    "line_total": 12.00,
                }
            ],
            "total": 12.00,
            "status": "Placed",
            "created_at": "2026-12-03T00:00:00+00:00",
        },
        {
            "id": 12,
            "customer_id": 7,
            "checkout_id": "chk-other-cust",
            "restaurant_id": 2,
            "restaurant_name": "Other Kitchen",
            "delivery_address": "500 Lake Rd",
            "items": [],
            "total": 9.00,
            "status": "Ready",
            "created_at": "2026-12-03T00:00:00+00:00",
        },
        {
            "id": 13,
            "customer_id": 1,
            "checkout_id": "chk-cancelled",
            "restaurant_id": 1,
            "restaurant_name": "Ramen Spot",
            "delivery_address": "10 Home Ave",
            "items": [],
            "total": 14.50,
            "status": "Cancelled",
            "created_at": "2026-12-03T00:00:00+00:00",
        },
    ]))

    monkeypatch.setattr(dependencies.user_service, "repository", users_repo)
    monkeypatch.setattr(dependencies.user_service, "_sessions", {})

    orders_service = OrderService(orders_repo)
    restaurant_service = RestaurantService(restaurants_repo)
    service = DeliveryService(
        deliveries_repo,
        orders_service,
        dependencies.user_service,
        restaurant_service,
    )

    monkeypatch.setattr(delivery_routers, "delivery_service", service)
    monkeypatch.setattr(dependencies, "order_service", orders_service)

    with TestClient(app) as client:
        accounts = [
            ("customer", "customer1@test.ca"),  # id 1
            ("owner", "owner1@test.ca"),        # id 2 (owns restaurant 1)
            ("driver", "driver1@test.ca"),      # id 3
            ("admin", "admin@test.ca"),         # id 4
            ("owner", "owner2@test.ca"),        # id 5 (owns restaurant 2)
            ("driver", "driver2@test.ca"),      # id 6
            ("customer", "customer2@test.ca"),  # id 7
        ]
        for role, email in accounts:
            created = client.post("/users", json={
                "name": role.title(),
                "last_name": "User",
                "email": email,
                "password": "secret123",
            })
            assert created.status_code == 201
            users_repo.update(created.json()["id"], {"role": role})

        yield client, deliveries_repo, orders_repo, users_repo, service


# ---------------------------------------------------------------------------
# US-24: Mark order ready (Restaurant)
# ---------------------------------------------------------------------------

def test_us24_ready_order_can_enter_delivery_pickup_queue(delivery_env):
    client, _, _, _, _ = delivery_env
    owner_headers = _auth_header(client, "owner1@test.ca")

    created = client.post("/deliveries", json={"order_id": 10}, headers=owner_headers)
    assert created.status_code == 201
    body = created.json()
    assert body["order_id"] == 10
    assert body["status"] == "Pending"
    assert body["driver_id"] is None


@pytest.mark.parametrize("order_id", [11, 13])
def test_us24_non_ready_or_cancelled_order_cannot_enter_delivery_queue(delivery_env, order_id):
    client, _, _, _, _ = delivery_env
    owner_headers = _auth_header(client, "owner1@test.ca")

    resp = client.post("/deliveries", json={"order_id": order_id}, headers=owner_headers)
    assert resp.status_code == 409


def test_us24_unknown_order_returns_404(delivery_env):
    client, _, _, _, _ = delivery_env
    owner_headers = _auth_header(client, "owner1@test.ca")

    resp = client.post("/deliveries", json={"order_id": 9999}, headers=owner_headers)
    assert resp.status_code == 404


# ---------------------------------------------------------------------------
# US-25: View orders ready for pickup (Courier)
# ---------------------------------------------------------------------------

def test_us25_delivery_record_includes_restaurant_and_delivery_address(delivery_env):
    client, _, _, _, _ = delivery_env
    owner_headers = _auth_header(client, "owner1@test.ca")
    driver1_headers = _auth_header(client, "driver1@test.ca")

    created = client.post("/deliveries", json={"order_id": 10}, headers=owner_headers)
    assert created.status_code == 201
    delivery_id = created.json()["id"]

    assigned = client.patch(
        f"/deliveries/{delivery_id}/assign",
        json={"driver_id": 3},
        headers=owner_headers,
    )
    assert assigned.status_code == 200

    listed = client.get("/deliveries", headers=driver1_headers)
    assert listed.status_code == 200
    rows = listed.json()
    assert len(rows) == 1
    assert rows[0]["restaurant_id"] == 1
    assert rows[0]["delivery_address"] == "10 Home Ave"


def test_us25_duplicate_active_delivery_for_same_order_is_rejected(delivery_env):
    client, _, _, _, _ = delivery_env
    owner_headers = _auth_header(client, "owner1@test.ca")

    first = client.post("/deliveries", json={"order_id": 10}, headers=owner_headers)
    assert first.status_code == 201

    duplicate = client.post("/deliveries", json={"order_id": 10}, headers=owner_headers)
    assert duplicate.status_code == 409


# ---------------------------------------------------------------------------
# US-26: Accept or decline delivery (Courier / Dispatch assignment)
# ---------------------------------------------------------------------------

def test_us26_assigning_active_driver_sets_driver_id_and_assigned_status(delivery_env):
    client, _, _, _, _ = delivery_env
    owner_headers = _auth_header(client, "owner1@test.ca")

    created = client.post("/deliveries", json={"order_id": 10}, headers=owner_headers)
    delivery_id = created.json()["id"]

    resp = client.patch(
        f"/deliveries/{delivery_id}/assign",
        json={"driver_id": 3},
        headers=owner_headers,
    )
    assert resp.status_code == 200
    assert resp.json()["driver_id"] == 3
    assert resp.json()["status"] == "Assigned"


def test_us26_assigning_non_driver_user_is_rejected(delivery_env):
    client, _, _, _, _ = delivery_env
    owner_headers = _auth_header(client, "owner1@test.ca")

    created = client.post("/deliveries", json={"order_id": 10}, headers=owner_headers)
    delivery_id = created.json()["id"]

    # User 1 is a customer, not a driver
    resp = client.patch(
        f"/deliveries/{delivery_id}/assign",
        json={"driver_id": 1},
        headers=owner_headers,
    )
    assert resp.status_code == 409


def test_us26_assigning_inactive_driver_is_rejected(delivery_env):
    client, _, _, users_repo, _ = delivery_env
    owner_headers = _auth_header(client, "owner1@test.ca")
    users_repo.update(3, {"is_active": False})

    created = client.post("/deliveries", json={"order_id": 10}, headers=owner_headers)
    delivery_id = created.json()["id"]

    resp = client.patch(
        f"/deliveries/{delivery_id}/assign",
        json={"driver_id": 3},
        headers=owner_headers,
    )
    assert resp.status_code == 409


def test_us26_assigning_nonexistent_driver_returns_404(delivery_env):
    client, _, _, _, _ = delivery_env
    owner_headers = _auth_header(client, "owner1@test.ca")

    created = client.post("/deliveries", json={"order_id": 10}, headers=owner_headers)
    delivery_id = created.json()["id"]

    resp = client.patch(
        f"/deliveries/{delivery_id}/assign",
        json={"driver_id": 9999},
        headers=owner_headers,
    )
    assert resp.status_code == 404


def test_us26_cannot_reassign_delivered_order(delivery_env):
    client, _, _, _, _ = delivery_env
    owner_headers = _auth_header(client, "owner1@test.ca")
    driver1_headers = _auth_header(client, "driver1@test.ca")

    created = client.post("/deliveries", json={"order_id": 10}, headers=owner_headers)
    delivery_id = created.json()["id"]
    client.patch(f"/deliveries/{delivery_id}/assign", json={"driver_id": 3}, headers=owner_headers)
    client.patch(f"/deliveries/{delivery_id}/status", json={"status": "Out for Delivery"}, headers=driver1_headers)
    client.patch(f"/deliveries/{delivery_id}/status", json={"status": "Delivered"}, headers=driver1_headers)

    reassign = client.patch(
        f"/deliveries/{delivery_id}/assign",
        json={"driver_id": 6},
        headers=owner_headers,
    )
    assert reassign.status_code == 409


def test_us26_cannot_reassign_delivery_out_for_delivery(delivery_env):
    client, deliveries_repo, _, _, _ = delivery_env
    owner_headers = _auth_header(client, "owner1@test.ca")
    driver1_headers = _auth_header(client, "driver1@test.ca")

    created = client.post("/deliveries", json={"order_id": 10}, headers=owner_headers)
    delivery_id = created.json()["id"]
    client.patch(f"/deliveries/{delivery_id}/assign", json={"driver_id": 3}, headers=owner_headers)
    client.patch(
        f"/deliveries/{delivery_id}/status",
        json={"status": "Out for Delivery"},
        headers=driver1_headers,
    )

    reassign = client.patch(
        f"/deliveries/{delivery_id}/assign",
        json={"driver_id": 6},
        headers=owner_headers,
    )
    assert reassign.status_code == 409
    assert deliveries_repo.get_by_id(delivery_id)["driver_id"] == 3
    assert deliveries_repo.get_by_id(delivery_id)["status"] == "Out for Delivery"


# ---------------------------------------------------------------------------
# US-27: Mark order picked up / Out for Delivery (Courier)
# ---------------------------------------------------------------------------

def test_us27_cannot_mark_out_for_delivery_without_assigned_driver(delivery_env):
    client, _, _, _, _ = delivery_env
    owner_headers = _auth_header(client, "owner1@test.ca")
    admin_headers = _auth_header(client, "admin@test.ca")

    created = client.post("/deliveries", json={"order_id": 10}, headers=owner_headers)
    delivery_id = created.json()["id"]

    resp = client.patch(
        f"/deliveries/{delivery_id}/status",
        json={"status": "Out for Delivery"},
        headers=admin_headers,
    )
    assert resp.status_code == 409


def test_us27_assigned_driver_can_mark_delivery_out_for_delivery(delivery_env):
    client, _, _, _, _ = delivery_env
    owner_headers = _auth_header(client, "owner1@test.ca")
    driver1_headers = _auth_header(client, "driver1@test.ca")

    created = client.post("/deliveries", json={"order_id": 10}, headers=owner_headers)
    delivery_id = created.json()["id"]
    created_at = created.json()["created_at"]

    client.patch(f"/deliveries/{delivery_id}/assign", json={"driver_id": 3}, headers=owner_headers)

    resp = client.patch(
        f"/deliveries/{delivery_id}/status",
        json={"status": "Out for Delivery"},
        headers=driver1_headers,
    )
    assert resp.status_code == 200
    assert resp.json()["status"] == "Out for Delivery"
    assert resp.json()["created_at"] == created_at


def test_us27_invalid_state_transitions_are_rejected(delivery_env):
    client, _, _, _, _ = delivery_env
    owner_headers = _auth_header(client, "owner1@test.ca")
    driver1_headers = _auth_header(client, "driver1@test.ca")
    admin_headers = _auth_header(client, "admin@test.ca")

    created = client.post("/deliveries", json={"order_id": 10}, headers=owner_headers)
    delivery_id = created.json()["id"]

    # Skip Assigned -> Out for Delivery straight to Delivered
    skip = client.patch(
        f"/deliveries/{delivery_id}/status",
        json={"status": "Delivered"},
        headers=admin_headers,
    )
    assert skip.status_code == 409

    # Assign and move to Out for Delivery, then try moving to Out for Delivery again
    client.patch(f"/deliveries/{delivery_id}/assign", json={"driver_id": 3}, headers=owner_headers)
    client.patch(f"/deliveries/{delivery_id}/status", json={"status": "Out for Delivery"}, headers=driver1_headers)
    repeat_out = client.patch(
        f"/deliveries/{delivery_id}/status",
        json={"status": "Out for Delivery"},
        headers=driver1_headers,
    )
    assert repeat_out.status_code == 409


# ---------------------------------------------------------------------------
# US-28: Mark order delivered (Courier)
# ---------------------------------------------------------------------------

def test_us28_unassigned_driver_cannot_mark_delivery_delivered(delivery_env):
    client, _, orders_repo, _, _ = delivery_env
    owner_headers = _auth_header(client, "owner1@test.ca")
    driver1_headers = _auth_header(client, "driver1@test.ca")
    driver2_headers = _auth_header(client, "driver2@test.ca")

    created = client.post("/deliveries", json={"order_id": 10}, headers=owner_headers)
    delivery_id = created.json()["id"]
    client.patch(f"/deliveries/{delivery_id}/assign", json={"driver_id": 3}, headers=owner_headers)
    client.patch(f"/deliveries/{delivery_id}/status", json={"status": "Out for Delivery"}, headers=driver1_headers)

    # Driver 2 (id 6) is not assigned to this delivery
    resp = client.patch(
        f"/deliveries/{delivery_id}/status",
        json={"status": "Delivered"},
        headers=driver2_headers,
    )
    assert resp.status_code == 403
    assert orders_repo.get_by_id(10)["status"] == "Out for Delivery"


def test_us28_assigned_driver_marks_delivered_and_updates_order_status(delivery_env):
    client, _, orders_repo, _, _ = delivery_env
    owner_headers = _auth_header(client, "owner1@test.ca")
    driver1_headers = _auth_header(client, "driver1@test.ca")

    created = client.post("/deliveries", json={"order_id": 10}, headers=owner_headers)
    delivery_id = created.json()["id"]
    client.patch(f"/deliveries/{delivery_id}/assign", json={"driver_id": 3}, headers=owner_headers)
    client.patch(f"/deliveries/{delivery_id}/status", json={"status": "Out for Delivery"}, headers=driver1_headers)

    resp = client.patch(
        f"/deliveries/{delivery_id}/status",
        json={"status": "Delivered"},
        headers=driver1_headers,
    )
    assert resp.status_code == 200
    assert resp.json()["status"] == "Delivered"
    assert orders_repo.get_by_id(10)["status"] == "Delivered"


def test_us28_duplicate_delivered_request_after_completion_returns_409(delivery_env):
    client, _, orders_repo, _, _ = delivery_env
    owner_headers = _auth_header(client, "owner1@test.ca")
    driver1_headers = _auth_header(client, "driver1@test.ca")

    created = client.post("/deliveries", json={"order_id": 10}, headers=owner_headers)
    delivery_id = created.json()["id"]
    client.patch(f"/deliveries/{delivery_id}/assign", json={"driver_id": 3}, headers=owner_headers)
    client.patch(
        f"/deliveries/{delivery_id}/status",
        json={"status": "Out for Delivery"},
        headers=driver1_headers,
    )
    delivered = client.patch(
        f"/deliveries/{delivery_id}/status",
        json={"status": "Delivered"},
        headers=driver1_headers,
    )
    assert delivered.status_code == 200
    assert orders_repo.get_by_id(10)["status"] == "Delivered"

    repeat_delivered = client.patch(
        f"/deliveries/{delivery_id}/status",
        json={"status": "Delivered"},
        headers=driver1_headers,
    )
    assert repeat_delivered.status_code == 409


def test_us28_cannot_create_second_delivery_after_order_is_delivered(delivery_env):
    client, _, _, _, _ = delivery_env
    owner_headers = _auth_header(client, "owner1@test.ca")
    driver1_headers = _auth_header(client, "driver1@test.ca")

    created = client.post("/deliveries", json={"order_id": 10}, headers=owner_headers)
    delivery_id = created.json()["id"]
    client.patch(f"/deliveries/{delivery_id}/assign", json={"driver_id": 3}, headers=owner_headers)
    client.patch(f"/deliveries/{delivery_id}/status", json={"status": "Out for Delivery"}, headers=driver1_headers)
    delivered = client.patch(f"/deliveries/{delivery_id}/status", json={"status": "Delivered"}, headers=driver1_headers)
    assert delivered.status_code == 200

    recreate = client.post("/deliveries", json={"order_id": 10}, headers=owner_headers)
    assert recreate.status_code == 409


# ---------------------------------------------------------------------------
# NFR-2: Role & ownership access enforcement + visibility scoping
# ---------------------------------------------------------------------------

def test_nfr2_other_owner_cannot_create_delivery_for_unowned_restaurant(delivery_env):
    client, _, _, _, _ = delivery_env
    other_owner_headers = _auth_header(client, "owner2@test.ca")

    resp = client.post("/deliveries", json={"order_id": 10}, headers=other_owner_headers)
    assert resp.status_code == 403


def test_nfr2_customer_cannot_create_or_update_delivery_status(delivery_env):
    client, _, _, _, _ = delivery_env
    owner_headers = _auth_header(client, "owner1@test.ca")
    customer1_headers = _auth_header(client, "customer1@test.ca")

    created = client.post("/deliveries", json={"order_id": 10}, headers=owner_headers)
    delivery_id = created.json()["id"]

    assert client.post("/deliveries", json={"order_id": 10}, headers=customer1_headers).status_code == 403
    assert client.patch(
        f"/deliveries/{delivery_id}/status",
        json={"status": "Out for Delivery"},
        headers=customer1_headers,
    ).status_code == 403


def test_nfr2_read_scoping_across_customer_driver_owner_and_admin(delivery_env):
    client, _, _, _, _ = delivery_env
    owner1_headers = _auth_header(client, "owner1@test.ca")
    owner2_headers = _auth_header(client, "owner2@test.ca")
    admin_headers = _auth_header(client, "admin@test.ca")
    driver1_headers = _auth_header(client, "driver1@test.ca")
    driver2_headers = _auth_header(client, "driver2@test.ca")
    customer1_headers = _auth_header(client, "customer1@test.ca")
    customer2_headers = _auth_header(client, "customer2@test.ca")

    # Delivery 1: order 10 (restaurant 1, customer 1) assigned to driver 3
    d1 = client.post("/deliveries", json={"order_id": 10}, headers=owner1_headers).json()["id"]
    client.patch(f"/deliveries/{d1}/assign", json={"driver_id": 3}, headers=owner1_headers)

    # Delivery 2: order 12 (restaurant 2, customer 7) assigned to driver 6
    d2 = client.post("/deliveries", json={"order_id": 12}, headers=owner2_headers).json()["id"]
    client.patch(f"/deliveries/{d2}/assign", json={"driver_id": 6}, headers=owner2_headers)

    assert [row["id"] for row in client.get("/deliveries", headers=customer1_headers).json()] == [d1]
    assert client.get(f"/deliveries/{d2}", headers=customer1_headers).status_code == 403
    assert [row["id"] for row in client.get("/deliveries", headers=customer2_headers).json()] == [d2]

    assert [row["id"] for row in client.get("/deliveries", headers=driver1_headers).json()] == [d1]
    assert client.get(f"/deliveries/{d2}", headers=driver1_headers).status_code == 403
    assert [row["id"] for row in client.get("/deliveries", headers=driver2_headers).json()] == [d2]

    assert [row["id"] for row in client.get("/deliveries", headers=owner1_headers).json()] == [d1]
    assert client.get(f"/deliveries/{d2}", headers=owner1_headers).status_code == 403

    assert {row["id"] for row in client.get("/deliveries", headers=admin_headers).json()} == {d1, d2}


# ---------------------------------------------------------------------------
# Concurrency, persistence, recovery & schema validation
# ---------------------------------------------------------------------------

def test_concurrent_delivery_creation_for_same_order_creates_only_one(delivery_env):
    client, deliveries_repo, _, _, _ = delivery_env
    owner_headers = _auth_header(client, "owner1@test.ca")
    start = Barrier(2, timeout=5)

    def attempt_create():
        start.wait()
        return client.post("/deliveries", json={"order_id": 10}, headers=owner_headers)

    with ThreadPoolExecutor(max_workers=2) as pool:
        f1 = pool.submit(attempt_create)
        f2 = pool.submit(attempt_create)
        statuses = sorted([f1.result().status_code, f2.result().status_code])

    assert statuses == [201, 409]
    assert len(deliveries_repo.get_all()) == 1


def test_overlapping_duplicate_check_and_create_rejects_second_delivery(delivery_env, monkeypatch):
    client, deliveries_repo, _, _, _ = delivery_env
    owner_headers = _auth_header(client, "owner1@test.ca")
    entered_check = Event()
    release_check = Event()
    original_get_active = deliveries_repo.get_active_by_order_id
    calls = {"count": 0}

    def slow_active_check(order_id):
        calls["count"] += 1
        if calls["count"] == 1:
            entered_check.set()
            assert release_check.wait(timeout=5)
        return original_get_active(order_id)

    monkeypatch.setattr(deliveries_repo, "get_active_by_order_id", slow_active_check)

    with ThreadPoolExecutor(max_workers=2) as pool:
        f1 = pool.submit(client.post, "/deliveries", json={"order_id": 10}, headers=owner_headers)
        assert entered_check.wait(timeout=5)
        f2 = pool.submit(client.post, "/deliveries", json={"order_id": 10}, headers=owner_headers)
        release_check.set()
        statuses = sorted([f1.result().status_code, f2.result().status_code])

    assert statuses == [201, 409]
    assert len(deliveries_repo.get_all()) == 1


def test_failed_order_save_on_out_for_delivery_can_be_retried(delivery_env, monkeypatch):
    client, deliveries_repo, orders_repo, _, service = delivery_env
    owner_headers = _auth_header(client, "owner1@test.ca")
    driver1_headers = _auth_header(client, "driver1@test.ca")

    created = client.post("/deliveries", json={"order_id": 10}, headers=owner_headers)
    delivery_id = created.json()["id"]
    client.patch(f"/deliveries/{delivery_id}/assign", json={"driver_id": 3}, headers=owner_headers)

    original_set_order_status = service._set_order_status
    fail_once = {"should_fail": True}

    def flaky_order_status(order_id: int, new_status: str) -> None:
        if new_status == "Out for Delivery" and fail_once["should_fail"]:
            fail_once["should_fail"] = False
            raise OSError("Simulated order write failure on dispatch")
        original_set_order_status(order_id, new_status)

    monkeypatch.setattr(service, "_set_order_status", flaky_order_status)

    with pytest.raises(OSError, match="Simulated order write failure on dispatch"):
        client.patch(
            f"/deliveries/{delivery_id}/status",
            json={"status": "Out for Delivery"},
            headers=driver1_headers,
        )

    assert deliveries_repo.get_by_id(delivery_id)["status"] == "Out for Delivery"
    assert orders_repo.get_by_id(10)["status"] == "Ready"

    retry = client.patch(
        f"/deliveries/{delivery_id}/status",
        json={"status": "Out for Delivery"},
        headers=driver1_headers,
    )
    assert retry.status_code == 200
    assert retry.json()["status"] == "Out for Delivery"
    assert orders_repo.get_by_id(10)["status"] == "Out for Delivery"


def test_failed_order_save_on_delivery_completion_can_be_retried(delivery_env, monkeypatch):
    client, deliveries_repo, orders_repo, _, service = delivery_env
    owner_headers = _auth_header(client, "owner1@test.ca")
    driver1_headers = _auth_header(client, "driver1@test.ca")

    created = client.post("/deliveries", json={"order_id": 10}, headers=owner_headers)
    delivery_id = created.json()["id"]
    client.patch(f"/deliveries/{delivery_id}/assign", json={"driver_id": 3}, headers=owner_headers)
    client.patch(
        f"/deliveries/{delivery_id}/status",
        json={"status": "Out for Delivery"},
        headers=driver1_headers,
    )

    original_set_order_status = service._set_order_status
    fail_once = {"should_fail": True}

    def flaky_order_status(order_id: int, new_status: str) -> None:
        if new_status == "Delivered" and fail_once["should_fail"]:
            fail_once["should_fail"] = False
            raise OSError("Simulated order write failure")
        original_set_order_status(order_id, new_status)

    monkeypatch.setattr(service, "_set_order_status", flaky_order_status)

    with pytest.raises(OSError, match="Simulated order write failure"):
        client.patch(
            f"/deliveries/{delivery_id}/status",
            json={"status": "Delivered"},
            headers=driver1_headers,
        )

    assert deliveries_repo.get_by_id(delivery_id)["status"] == "Delivered"
    assert orders_repo.get_by_id(10)["status"] == "Out for Delivery"

    retry = client.patch(
        f"/deliveries/{delivery_id}/status",
        json={"status": "Delivered"},
        headers=driver1_headers,
    )
    assert retry.status_code == 200
    assert retry.json()["status"] == "Delivered"
    assert orders_repo.get_by_id(10)["status"] == "Delivered"


def test_status_update_rejected_when_linked_order_is_cancelled(delivery_env):
    client, _, orders_repo, _, _ = delivery_env
    owner_headers = _auth_header(client, "owner1@test.ca")
    driver1_headers = _auth_header(client, "driver1@test.ca")

    created = client.post("/deliveries", json={"order_id": 10}, headers=owner_headers)
    delivery_id = created.json()["id"]
    client.patch(f"/deliveries/{delivery_id}/assign", json={"driver_id": 3}, headers=owner_headers)

    orders_repo.update_status(10, "Cancelled")

    resp = client.patch(
        f"/deliveries/{delivery_id}/status",
        json={"status": "Out for Delivery"},
        headers=driver1_headers,
    )
    assert resp.status_code == 409
    assert orders_repo.get_by_id(10)["status"] == "Cancelled"


def test_persistence_across_fresh_repositories_leaves_no_tmp_files(delivery_env):
    client, deliveries_repo, orders_repo, _, _ = delivery_env
    owner_headers = _auth_header(client, "owner1@test.ca")
    driver1_headers = _auth_header(client, "driver1@test.ca")

    created = client.post("/deliveries", json={"order_id": 10}, headers=owner_headers)
    delivery_id = created.json()["id"]
    client.patch(f"/deliveries/{delivery_id}/assign", json={"driver_id": 3}, headers=owner_headers)
    client.patch(f"/deliveries/{delivery_id}/status", json={"status": "Out for Delivery"}, headers=driver1_headers)
    client.patch(f"/deliveries/{delivery_id}/status", json={"status": "Delivered"}, headers=driver1_headers)

    reloaded_deliveries = DeliveryRepository(deliveries_repo.data_path)
    reloaded_orders = OrderRepository(orders_repo.data_path)

    assert reloaded_deliveries.get_by_id(delivery_id)["status"] == "Delivered"
    assert reloaded_orders.get_by_id(10)["status"] == "Delivered"
    assert not deliveries_repo.data_path.with_suffix(".tmp").exists()
    assert not orders_repo.data_path.with_suffix(".tmp").exists()


def test_strict_schema_rejects_extra_fields_and_invalid_ids(delivery_env):
    client, _, _, _, _ = delivery_env
    owner_headers = _auth_header(client, "owner1@test.ca")
    driver1_headers = _auth_header(client, "driver1@test.ca")

    bad_create = client.post(
        "/deliveries",
        json={"order_id": 10, "extra": "nope"},
        headers=owner_headers,
    )
    assert bad_create.status_code == 422

    bad_id = client.post("/deliveries", json={"order_id": 0}, headers=owner_headers)
    assert bad_id.status_code == 422

    created = client.post("/deliveries", json={"order_id": 10}, headers=owner_headers)
    delivery_id = created.json()["id"]

    bad_assign = client.patch(
        f"/deliveries/{delivery_id}/assign",
        json={"driver_id": -2},
        headers=owner_headers,
    )
    assert bad_assign.status_code == 422

    bad_status = client.patch(
        f"/deliveries/{delivery_id}/status",
        json={"status": "Delivered", "unexpected": True},
        headers=driver1_headers,
    )
    assert bad_status.status_code == 422


def test_dispatch_updates_order_status_to_out_for_delivery(delivery_env):
    client, _, orders_repo, _, _ = delivery_env
    owner_headers = _auth_header(client, "owner1@test.ca")
    driver1_headers = _auth_header(client, "driver1@test.ca")

    created = client.post("/deliveries", json={"order_id": 10}, headers=owner_headers)
    delivery_id = created.json()["id"]
    client.patch(f"/deliveries/{delivery_id}/assign", json={"driver_id": 3}, headers=owner_headers)

    resp = client.patch(
        f"/deliveries/{delivery_id}/status",
        json={"status": "Out for Delivery"},
        headers=driver1_headers,
    )
    assert resp.status_code == 200
    assert resp.json()["status"] == "Out for Delivery"
    assert orders_repo.get_by_id(10)["status"] == "Out for Delivery"