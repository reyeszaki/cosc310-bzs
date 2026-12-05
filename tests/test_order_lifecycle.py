import pytest

from app.api import dependencies
from app.api.routers import delivery_routers
from app.repository.delivery_repo import DeliveryRepository
from app.services.delivery_service import DeliveryService
from app.services.restaurant_service import RestaurantService
from tests.checkout_fixtures import setup_checkout, second_customer_headers, sign_up_and_sign_in


@pytest.fixture
def placed_order(setup_checkout):
    client, folder, customer_headers, carts, orders, _, _, order_repo = setup_checkout
    order = client.post('/checkout', headers=customer_headers).json()
    admin_headers = sign_up_and_sign_in(client, 'Admin', 'admin@test.ca')
    admin = dependencies.user_service.repository.get_by_email('admin@test.ca')
    dependencies.user_service.repository.update(admin['id'], {'role': 'admin'})
    return client, folder, customer_headers, admin_headers, order, order_repo, carts, orders


def test_admin_can_start_order_preparation(placed_order):
    client, _, _, admin_headers, order, repo, *_ = placed_order
    response = client.patch(f"/orders/{order['id']}/status", headers=admin_headers, json={'status': 'Preparing'})
    assert response.status_code == 200
    assert repo.get_by_id(order['id'])['status'] == 'Preparing'


def test_admin_can_mark_preparing_order_ready(placed_order):
    client, _, _, admin_headers, order, repo, *_ = placed_order
    repo.update_status(order['id'], 'Preparing')
    response = client.patch(f"/orders/{order['id']}/status", headers=admin_headers, json={'status': 'Ready'})
    assert response.status_code == 200
    assert repo.get_by_id(order['id'])['status'] == 'Ready'


def test_order_cannot_skip_preparation(placed_order):
    client, _, _, admin_headers, order, repo, *_ = placed_order
    before = repo.data_path.read_bytes()
    response = client.patch(f"/orders/{order['id']}/status", headers=admin_headers, json={'status': 'Ready'})
    assert response.status_code == 409
    assert repo.data_path.read_bytes() == before


def test_customer_cannot_change_preparation_status(placed_order):
    client, _, customer_headers, _, order, repo, *_ = placed_order
    before = repo.data_path.read_bytes()
    response = client.patch(f"/orders/{order['id']}/status", headers=customer_headers, json={'status': 'Preparing'})
    assert response.status_code == 403
    assert repo.data_path.read_bytes() == before


def test_preparation_status_requires_authentication(placed_order):
    client, _, _, _, order, *_ = placed_order
    assert client.patch(f"/orders/{order['id']}/status", json={'status': 'Preparing'}).status_code == 401


def test_customer_can_cancel_own_placed_order(placed_order):
    client, _, customer_headers, _, order, repo, *_ = placed_order
    response = client.post(f"/orders/{order['id']}/cancel", headers=customer_headers)
    assert response.status_code == 200
    assert repo.get_by_id(order['id'])['status'] == 'Cancelled'


def test_customer_cannot_cancel_another_customers_order(placed_order, second_customer_headers):
    client, _, _, _, order, repo, *_ = placed_order
    before = repo.data_path.read_bytes()
    response = client.post(f"/orders/{order['id']}/cancel", headers=second_customer_headers)
    assert response.status_code == 404
    assert repo.data_path.read_bytes() == before


@pytest.mark.parametrize('status', ['Preparing', 'Ready', 'Out for Delivery', 'Delivered', 'Cancelled'])
def test_customer_cannot_cancel_order_after_placed_state(placed_order, status):
    client, _, customer_headers, _, order, repo, *_ = placed_order
    repo.update_status(order['id'], status)
    before = repo.data_path.read_bytes()
    response = client.post(f"/orders/{order['id']}/cancel", headers=customer_headers)
    assert response.status_code == 409
    assert repo.data_path.read_bytes() == before


def test_cancel_requires_authentication(placed_order):
    client, _, _, _, order, *_ = placed_order
    assert client.post(f"/orders/{order['id']}/cancel").status_code == 401


def test_repository_rejects_outdated_expected_status(placed_order):
    _, _, _, _, order, repo, *_ = placed_order
    repo.update_status(order['id'], 'Preparing')
    before = repo.data_path.read_bytes()
    with pytest.raises(ValueError, match='Order status changed'):
        repo.update_status(order['id'], 'Cancelled', expected_status='Placed')
    assert repo.data_path.read_bytes() == before


def test_missing_order_status_update_returns_404(placed_order):
    client, _, _, admin_headers, _, *_ = placed_order
    response = client.patch('/orders/999/status', headers=admin_headers, json={'status': 'Preparing'})
    assert response.status_code == 404


def test_checkout_order_can_complete_lifecycle_and_delivery(placed_order, monkeypatch):
    client, folder, customer_headers, admin_headers, order, repo, carts, orders = placed_order
    driver_headers = sign_up_and_sign_in(client, 'Driver', 'driver@test.ca')
    driver = dependencies.user_service.repository.get_by_email('driver@test.ca')
    dependencies.user_service.repository.update(driver['id'], {'role': 'driver'})
    service = DeliveryService(
        DeliveryRepository(folder / 'deliveries.json'), orders,
        dependencies.user_service, RestaurantService(carts.restaurant_repo),
    )
    monkeypatch.setattr(delivery_routers, 'delivery_service', service)

    for status in ('Preparing', 'Ready'):
        response = client.patch(f"/orders/{order['id']}/status", headers=admin_headers, json={'status': status})
        assert response.status_code == 200
    created = client.post('/deliveries', headers=admin_headers, json={'order_id': order['id']})
    assert created.status_code == 201
    delivery_id = created.json()['id']
    assigned = client.patch(f'/deliveries/{delivery_id}/assign', headers=admin_headers, json={'driver_id': driver['id']})
    assert assigned.status_code == 200
    for status in ('Out for Delivery', 'Delivered'):
        updated = client.patch(f'/deliveries/{delivery_id}/status', headers=driver_headers, json={'status': status})
        assert updated.status_code == 200
        assert repo.get_by_id(order['id'])['status'] == status
    saved = client.get(f"/orders/{order['id']}", headers=customer_headers)
    assert saved.status_code == 200
    assert saved.json()['status'] == 'Delivered'
