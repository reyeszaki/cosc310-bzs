import json

import pytest

from app.api import dependencies
from app.repository.orders_repo import OrderRepository
from app.services.orders_service import OrderService
from app.services.users_service import UserService
from tests.checkout_fixtures import setup_checkout, second_customer_headers
from tests.test_management_permissions import management_data


@pytest.fixture
def incoming_orders(management_data, tmp_path, monkeypatch):
    client, tokens, restaurants, menus, users, restaurant_file, menu_file = management_data
    orders = OrderService(OrderRepository(tmp_path / 'orders.json'))
    for restaurant_id in (1, 2):
        orders.create_order(1, restaurant_id, 'Cafe', '10 Home St', [], 0, 'cart-' + str(restaurant_id))
    monkeypatch.setattr(dependencies, 'order_service', orders)
    return client, tokens, restaurants, users, orders


def test_owner_reads_only_assigned_restaurant_orders(incoming_orders):
    client, tokens, restaurants, users, orders = incoming_orders
    response = client.get('/restaurants/1/orders', headers=tokens['owner1@example.ca'])
    assert response.status_code == 200
    assert [order['restaurant_id'] for order in response.json()] == [1]


def test_other_owner_cannot_read_restaurant_orders(incoming_orders):
    client, tokens, restaurants, users, orders = incoming_orders
    before = orders.repository.data_path.read_bytes()
    response = client.get('/restaurants/1/orders', headers=tokens['owner2@example.ca'])
    assert response.status_code == 403
    assert orders.repository.data_path.read_bytes() == before


def test_admin_reads_unassigned_restaurant_orders(incoming_orders):
    client, tokens, restaurants, users, orders = incoming_orders
    response = client.get('/restaurants/3/orders', headers=tokens['admin@example.ca'])
    assert response.status_code == 200
    assert response.json() == []


def test_admin_reads_another_owners_restaurant_orders(incoming_orders):
    client, tokens, restaurants, users, orders = incoming_orders
    response = client.get('/restaurants/2/orders', headers=tokens['admin@example.ca'])
    assert response.status_code == 200
    assert [order['restaurant_id'] for order in response.json()] == [2]


def test_customer_cannot_read_restaurant_order_queue(incoming_orders):
    client, tokens, restaurants, users, orders = incoming_orders
    assert client.get('/restaurants/1/orders', headers=tokens['customer@example.ca']).status_code == 403


def test_restaurant_order_queue_requires_token(incoming_orders):
    client, *_ = incoming_orders
    assert client.get('/restaurants/1/orders').status_code == 401


def test_restaurant_order_queue_rejects_invalid_token(incoming_orders):
    client, *_ = incoming_orders
    response = client.get('/restaurants/1/orders', headers={'Authorization': 'Bearer invalid'})
    assert response.status_code == 401
    assert response.headers['www-authenticate'] == 'Bearer'


def test_deactivated_owner_cannot_read_restaurant_orders(incoming_orders):
    client, tokens, restaurants, users, orders = incoming_orders
    users.update(2, {'is_active': False})
    response = client.get('/restaurants/1/orders', headers=tokens['owner1@example.ca'])
    assert response.status_code == 401


def test_missing_restaurant_order_queue_returns_404(incoming_orders):
    client, tokens, restaurants, users, orders = incoming_orders
    assert client.get('/restaurants/99/orders', headers=tokens['admin@example.ca']).status_code == 404


def test_restaurant_order_service_checks_ownership(incoming_orders):
    client, tokens, restaurants, users, orders = incoming_orders
    with pytest.raises(PermissionError):
        orders.get_restaurant_orders(1, dependencies.user_service.get_user(3), restaurants)


def test_restaurant_order_access_uses_current_ownership(incoming_orders):
    client, tokens, restaurants, users, orders = incoming_orders
    restaurants.repository.update(1, {'owner_id': 3})
    assert client.get('/restaurants/1/orders', headers=tokens['owner1@example.ca']).status_code == 403


def test_restaurant_order_access_uses_current_role(incoming_orders):
    client, tokens, restaurants, users, orders = incoming_orders
    users.update(2, {'role': 'customer'})
    assert client.get('/restaurants/1/orders', headers=tokens['owner1@example.ca']).status_code == 403


def test_customer_cannot_change_profile_identity(setup_checkout):
    client, folder, headers, *_ = setup_checkout
    before = (folder / 'users.json').read_bytes()
    response = client.put('/users/me', headers=headers, json={'id': 2})
    assert response.status_code == 422
    assert (folder / 'users.json').read_bytes() == before


def test_logout_invalidates_token(setup_checkout):
    client, _, headers, *_ = setup_checkout
    assert client.post('/auth/logout', headers=headers).status_code == 204
    assert client.get('/users/me', headers=headers).status_code == 401


def test_invalid_token_cannot_change_profile(setup_checkout):
    client, folder, *_ = setup_checkout
    before = (folder / 'users.json').read_bytes()
    response = client.put('/users/me', headers={'Authorization': 'Bearer invalid'}, json={'name': 'Changed'})
    assert response.status_code == 401
    assert (folder / 'users.json').read_bytes() == before


def test_deactivation_invalidates_existing_session(setup_checkout):
    client, _, headers, *_ = setup_checkout
    assert client.post('/users/me/deactivate', headers=headers).status_code == 200
    assert client.get('/users/me', headers=headers).status_code == 401


@pytest.mark.parametrize('role', ['owner', 'admin', 'driver'])
def test_non_customer_cannot_read_cart(setup_checkout, role):
    client, folder, headers, *_ = setup_checkout
    dependencies.user_service.repository.update(1, {'role': role})
    before = (folder / 'carts.json').read_bytes()
    assert client.get('/cart', headers=headers).status_code == 403
    assert (folder / 'carts.json').read_bytes() == before


@pytest.mark.parametrize('method,path,body,expected_status', [
    ('POST', '/cart/items', {'restaurant_id': 1, 'menu_item_id': 1, 'quantity': 1}, 201),
    ('PATCH', '/cart/items/1', {'quantity': 7}, 404),
    ('DELETE', '/cart/items/1', None, 404),
    ('DELETE', '/cart/items', None, 200),
])
def test_cart_mutation_uses_signed_in_customer(
    setup_checkout, second_customer_headers, method, path, body, expected_status,
):
    client, folder, headers, *_ = setup_checkout
    before = json.loads((folder / 'carts.json').read_text())
    response = client.request(method, path + '?customer_id=1', headers=second_customer_headers, json=body)
    assert response.status_code == expected_status
    after = json.loads((folder / 'carts.json').read_text())
    assert after['1'] == before['1']


def test_cart_body_cannot_choose_customer(setup_checkout, second_customer_headers):
    client, folder, *_ = setup_checkout
    before = (folder / 'carts.json').read_bytes()
    response = client.post('/cart/items', headers=second_customer_headers, json={
        'customer_id': 1, 'restaurant_id': 1, 'menu_item_id': 1, 'quantity': 1,
    })
    assert response.status_code == 422
    assert (folder / 'carts.json').read_bytes() == before


def test_checkout_cannot_use_another_customer_id(setup_checkout, second_customer_headers):
    client, folder, *_ = setup_checkout
    before = (folder / 'carts.json').read_bytes()
    response = client.post('/checkout?customer_id=1', headers=second_customer_headers)
    assert response.status_code == 409
    assert (folder / 'carts.json').read_bytes() == before
    assert dependencies.order_service.repository.get_all() == []


def test_driver_cannot_read_restaurant_order_queue(incoming_orders):
    client, tokens, restaurants, users, orders = incoming_orders
    users.update(1, {'role': 'driver'})
    assert client.get('/restaurants/1/orders', headers=tokens['customer@example.ca']).status_code == 403


@pytest.mark.parametrize('role', ['admin', 'driver'])
def test_non_customer_cannot_checkout(setup_checkout, role):
    client, folder, headers, *_ = setup_checkout
    dependencies.user_service.repository.update(1, {'role': role})
    before = (folder / 'carts.json').read_bytes()
    assert client.post('/checkout', headers=headers).status_code == 403
    assert (folder / 'carts.json').read_bytes() == before
    assert dependencies.order_service.repository.get_all() == []


def test_wrong_password_does_not_create_session(setup_checkout):
    client, *_ = setup_checkout
    before = dependencies.user_service._sessions.copy()
    response = client.post('/auth/login', json={'email': 'ana@example.ca', 'password': 'wrong123'})
    assert response.status_code == 401
    assert dependencies.user_service._sessions == before


def test_server_restart_invalidates_session(setup_checkout):
    client, _, headers, *_ = setup_checkout
    restarted = UserService(dependencies.user_service.repository)
    with pytest.raises(PermissionError):
        restarted.get_user_by_token(headers['Authorization'].removeprefix('Bearer '))
