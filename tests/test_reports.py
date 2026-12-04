import json

import pytest
from fastapi.testclient import TestClient

from app.api import dependencies
from app.api.routers.orders_routers import get_order_service
from app.main import app
from app.repository.orders_repo import OrderRepository
from app.repository.users_repo import UserRepository
from app.services.orders_service import OrderService
from app.services.reports_service import ReportService
from tests.test_checkout import setup_checkout


@pytest.fixture
def report_data(tmp_path, monkeypatch):
    path = tmp_path / 'orders.json'
    path.write_text('[]')
    repository = OrderRepository(path)
    service = ReportService(repository)
    orders = OrderService(repository)
    monkeypatch.setitem(app.dependency_overrides, get_order_service, lambda: orders)
    monkeypatch.setattr(dependencies.user_service, 'repository', UserRepository(tmp_path / 'users.json'))
    monkeypatch.setattr(dependencies.user_service, '_sessions', {})
    with TestClient(app) as client:
        yield service, path, client


def sign_in(client, role):
    email = role + '@test.ca'
    created = client.post('/users', json={
        'name': 'Test', 'last_name': 'User', 'email': email, 'password': 'test1234',
    })
    assert created.status_code == 201
    user_id = created.json()['id']
    dependencies.user_service.repository.update(user_id, {'role': role})
    response = client.post('/auth/login', json={'email': email, 'password': 'test1234'})
    assert response.status_code == 200
    return {'Authorization': 'Bearer ' + response.json()['access_token']}


def test_order_counts_group_persisted_statuses(report_data):
    service, path, client = report_data
    path.write_text(json.dumps([{'status': 'Placed'}, {'status': 'Delivered'}, {'status': 'Placed'}]))
    counts = {row.status: row.count for row in service.get_order_counts()}
    assert counts == {'Placed': 2, 'Delivered': 1}


def test_cancelled_orders_have_their_own_count(report_data):
    service, path, client = report_data
    path.write_text(json.dumps([{'status': 'Cancelled'}, {'status': 'Cancelled'}]))
    rows = service.get_order_counts()
    assert len(rows) == 1
    assert rows[0].status == 'Cancelled'
    assert rows[0].count == 2


def test_statuses_without_orders_are_omitted(report_data):
    service, path, client = report_data
    path.write_text(json.dumps([{'status': 'Placed'}]))
    assert [row.status for row in service.get_order_counts()] == ['Placed']


def test_order_counts_return_empty_list_for_empty_data(report_data):
    service, path, client = report_data
    assert service.get_order_counts() == []


def test_order_counts_are_sorted_by_status(report_data):
    service, path, client = report_data
    path.write_text(json.dumps([{'status': 'Placed'}, {'status': 'Cancelled'}, {'status': 'Delivered'}]))
    assert [row.status for row in service.get_order_counts()] == ['Cancelled', 'Delivered', 'Placed']


def test_order_counts_reflect_a_persisted_status_change(report_data):
    service, path, client = report_data
    path.write_text(json.dumps([{'id': 1, 'status': 'Placed'}]))
    service.get_order_counts()
    path.write_text(json.dumps([{'id': 1, 'status': 'Delivered'}]))
    rows = service.get_order_counts()
    assert rows[0].status == 'Delivered'
    assert rows[0].count == 1


def test_missing_order_file_is_not_created_by_report(tmp_path):
    path = tmp_path / 'orders.json'
    service = ReportService(OrderRepository(path))
    assert service.get_order_counts() == []
    assert not path.exists()


def test_admin_can_read_order_counts(report_data):
    service, path, client = report_data
    path.write_text(json.dumps([{'status': 'Placed'}, {'status': 'Placed'}]))
    response = client.get('/reports/orders-by-status', headers=sign_in(client, 'admin'))
    assert response.status_code == 200
    assert response.json() == [{'status': 'Placed', 'count': 2}]


@pytest.mark.parametrize('role', ['customer', 'owner', 'driver'])
def test_other_roles_cannot_read_order_counts(report_data, role):
    service, path, client = report_data
    response = client.get('/reports/orders-by-status', headers=sign_in(client, role))
    assert response.status_code == 403


def test_order_counts_require_sign_in(report_data):
    service, path, client = report_data
    assert client.get('/reports/orders-by-status').status_code == 401


def test_order_counts_reject_invalid_token(report_data):
    service, path, client = report_data
    response = client.get('/reports/orders-by-status', headers={'Authorization': 'Bearer invalid'})
    assert response.status_code == 401


def test_deactivated_admin_cannot_read_order_counts(report_data):
    service, path, client = report_data
    headers = sign_in(client, 'admin')
    dependencies.user_service.repository.update(1, {'is_active': False})
    assert client.get('/reports/orders-by-status', headers=headers).status_code == 401


def test_order_count_request_does_not_change_saved_orders(report_data):
    service, path, client = report_data
    path.write_text(json.dumps([{'id': 7, 'status': 'Placed', 'total': 12.40, 'items': []}]))
    before = path.read_bytes()
    assert client.get('/reports/orders-by-status', headers=sign_in(client, 'admin')).status_code == 200
    assert path.read_bytes() == before


def test_order_count_route_is_documented(report_data):
    service, path, client = report_data
    operation = client.get('/openapi.json').json()['paths']['/reports/orders-by-status']['get']
    assert operation['description']
    assert {'200', '401', '403'} <= operation['responses'].keys()
    assert operation['responses']['200']['content']['application/json']['schema']['type'] == 'array'


def test_revenue_sums_saved_delivered_totals(report_data):
    service, path, client = report_data
    path.write_text(json.dumps([
        {'restaurant_id': 1, 'status': 'Delivered', 'total': 12.40},
        {'restaurant_id': 1, 'status': 'Delivered', 'total': 6.20},
    ]))
    assert service.get_restaurant_revenue()[0].revenue == 18.60


def test_revenue_is_grouped_by_restaurant_id(report_data):
    service, path, client = report_data
    path.write_text(json.dumps([
        {'restaurant_id': 2, 'restaurant_name': 'Cafe', 'status': 'Delivered', 'total': 7.00},
        {'restaurant_id': 1, 'restaurant_name': 'Cafe', 'status': 'Delivered', 'total': 4.00},
    ]))
    rows = service.get_restaurant_revenue()
    assert [(row.restaurant_id, row.revenue) for row in rows] == [(1, 4.00), (2, 7.00)]


def test_cancelled_orders_do_not_contribute_revenue(report_data):
    service, path, client = report_data
    path.write_text(json.dumps([
        {'restaurant_id': 1, 'status': 'Delivered', 'total': 6.20},
        {'restaurant_id': 1, 'status': 'Cancelled', 'total': 50.00},
    ]))
    assert service.get_restaurant_revenue()[0].revenue == 6.20


@pytest.mark.parametrize('status', ['Placed', 'Preparing', 'Ready', 'Out for Delivery'])
def test_undelivered_orders_do_not_contribute_revenue(report_data, status):
    service, path, client = report_data
    path.write_text(json.dumps([{'restaurant_id': 1, 'status': status, 'total': 50.00}]))
    assert service.get_restaurant_revenue() == []


def test_revenue_uses_cents_for_addition(report_data):
    service, path, client = report_data
    path.write_text(json.dumps([
        {'restaurant_id': 1, 'status': 'Delivered', 'total': 0.10},
        {'restaurant_id': 1, 'status': 'Delivered', 'total': 0.20},
    ]))
    assert service.get_restaurant_revenue()[0].revenue == 0.30


def test_revenue_stays_the_same_after_menu_prices_change(report_data):
    from app.repository.menu_repo import MenuRepository

    service, path, client = report_data
    menus = MenuRepository(path.parent / 'menu_items.json')
    menus.save([{'id': 1, 'restaurant_id': 1, 'price': 3.10}])
    path.write_text(json.dumps([{
        'restaurant_id': 1, 'status': 'Delivered', 'total': 6.20,
        'items': [{'menu_item_id': 1, 'quantity': 2, 'unit_price': 3.10}],
    }]))
    before = service.get_restaurant_revenue()[0].revenue
    menus.save([{'id': 1, 'restaurant_id': 1, 'price': 90.00}])
    assert service.get_restaurant_revenue()[0].revenue == before == 6.20


def test_revenue_keeps_the_saved_restaurant_name(report_data):
    service, path, client = report_data
    path.write_text(json.dumps([{
        'restaurant_id': 1, 'restaurant_name': 'Original Cafe', 'status': 'Delivered', 'total': 6.20,
    }]))
    restaurants = path.parent / 'restaurants.json'
    restaurants.write_text(json.dumps([{'id': 1, 'name': 'Renamed Cafe'}]))
    assert service.get_restaurant_revenue()[0].restaurant_name == 'Original Cafe'


def test_revenue_combines_renamed_restaurant_snapshots_by_id(report_data):
    service, path, client = report_data
    path.write_text(json.dumps([
        {'restaurant_id': 1, 'restaurant_name': 'Original Cafe', 'status': 'Delivered', 'total': 6.20},
        {'restaurant_id': 1, 'restaurant_name': 'New Cafe', 'status': 'Delivered', 'total': 7.00},
    ]))
    rows = service.get_restaurant_revenue()
    assert len(rows) == 1
    assert rows[0].restaurant_name == 'Original Cafe'
    assert rows[0].revenue == 13.20


def test_revenue_handles_older_orders_without_restaurant_names(report_data):
    service, path, client = report_data
    path.write_text(json.dumps([{'restaurant_id': 1, 'status': 'Delivered', 'total': 6.20}]))
    row = service.get_restaurant_revenue()[0]
    assert row.restaurant_id == 1
    assert row.restaurant_name is None
    assert row.revenue == 6.20


def test_revenue_is_empty_without_orders(report_data):
    service, path, client = report_data
    assert service.get_restaurant_revenue() == []


def test_revenue_read_does_not_create_a_missing_file(tmp_path):
    path = tmp_path / 'orders.json'
    assert ReportService(OrderRepository(path)).get_restaurant_revenue() == []
    assert not path.exists()


def test_admin_can_read_revenue(report_data):
    service, path, client = report_data
    path.write_text(json.dumps([{'restaurant_id': 1, 'status': 'Delivered', 'total': 6.20}]))
    response = client.get('/reports/revenue-by-restaurant', headers=sign_in(client, 'admin'))
    assert response.status_code == 200
    assert response.json() == [{'restaurant_id': 1, 'restaurant_name': None, 'revenue': 6.20}]


@pytest.mark.parametrize('role', ['customer', 'owner', 'driver'])
def test_other_roles_cannot_read_revenue(report_data, role):
    service, path, client = report_data
    assert client.get('/reports/revenue-by-restaurant', headers=sign_in(client, role)).status_code == 403


def test_revenue_requires_sign_in(report_data):
    service, path, client = report_data
    assert client.get('/reports/revenue-by-restaurant').status_code == 401


def test_revenue_request_does_not_change_saved_orders(report_data):
    service, path, client = report_data
    path.write_text(json.dumps([{'id': 1, 'restaurant_id': 1, 'status': 'Delivered', 'total': 6.20}]))
    before = path.read_bytes()
    assert client.get('/reports/revenue-by-restaurant', headers=sign_in(client, 'admin')).status_code == 200
    assert path.read_bytes() == before


def test_revenue_route_is_documented(report_data):
    service, path, client = report_data
    operation = client.get('/openapi.json').json()['paths']['/reports/revenue-by-restaurant']['get']
    assert 'delivered' in operation['description']
    assert {'200', '401', '403'} <= operation['responses'].keys()


def test_revenue_reflects_an_order_after_delivery(setup_checkout):
    client, folder, headers, carts, orders, menus, cart_repo, order_repo = setup_checkout
    placed = client.post('/checkout', headers=headers)
    assert placed.status_code == 201
    dependencies.user_service.repository.update(1, {'role': 'admin'})
    assert client.get('/reports/revenue-by-restaurant', headers=headers).json() == []

    saved = order_repo.get_all()
    saved[0]['status'] = 'Delivered'
    (folder / 'orders.json').write_text(json.dumps(saved))

    response = client.get('/reports/revenue-by-restaurant', headers=headers)
    assert response.status_code == 200
    assert response.json() == [{
        'restaurant_id': 1, 'restaurant_name': placed.json()['restaurant_name'], 'revenue': placed.json()['total'],
    }]


def test_popularity_sums_item_quantities_instead_of_order_count(report_data):
    service, path, client = report_data
    path.write_text(json.dumps([
        {'restaurant_id': 1, 'status': 'Delivered', 'items': [{'menu_item_id': 1, 'name': 'Tea', 'quantity': 3}]},
        {'restaurant_id': 1, 'status': 'Delivered', 'items': [{'menu_item_id': 1, 'name': 'Tea', 'quantity': 5}]},
    ]))
    assert service.get_most_ordered_items()[0].total_quantity == 8


def test_popularity_is_sorted_by_quantity_descending(report_data):
    service, path, client = report_data
    path.write_text(json.dumps([{'restaurant_id': 1, 'status': 'Delivered', 'items': [
        {'menu_item_id': 1, 'name': 'Tea', 'quantity': 1},
        {'menu_item_id': 2, 'name': 'Rice', 'quantity': 3},
        {'menu_item_id': 3, 'name': 'Soup', 'quantity': 2},
    ]}]))
    assert [row.menu_item_id for row in service.get_most_ordered_items()] == [2, 3, 1]


def test_popularity_ties_use_restaurant_then_item_id(report_data):
    service, path, client = report_data
    path.write_text(json.dumps([
        {'restaurant_id': 2, 'status': 'Delivered', 'items': [{'menu_item_id': 1, 'name': 'Soup', 'quantity': 4}]},
        {'restaurant_id': 1, 'status': 'Delivered', 'items': [
            {'menu_item_id': 2, 'name': 'Rice', 'quantity': 4},
            {'menu_item_id': 1, 'name': 'Tea', 'quantity': 4},
        ]},
    ]))
    assert [(row.restaurant_id, row.menu_item_id) for row in service.get_most_ordered_items()] == [(1, 1), (1, 2), (2, 1)]


@pytest.mark.parametrize('status', ['Placed', 'Preparing', 'Ready', 'Out for Delivery', 'Cancelled'])
def test_ineligible_orders_do_not_contribute_to_popularity(report_data, status):
    service, path, client = report_data
    path.write_text(json.dumps([{'restaurant_id': 1, 'status': status, 'items': [
        {'menu_item_id': 1, 'name': 'Tea', 'quantity': 10},
    ]}]))
    assert service.get_most_ordered_items() == []


def test_different_items_with_the_same_name_stay_separate(report_data):
    service, path, client = report_data
    path.write_text(json.dumps([{'restaurant_id': 1, 'status': 'Delivered', 'items': [
        {'menu_item_id': 1, 'name': 'Tea', 'quantity': 2},
        {'menu_item_id': 2, 'name': 'Tea', 'quantity': 3},
    ]}]))
    rows = service.get_most_ordered_items()
    assert [(row.menu_item_id, row.total_quantity) for row in rows] == [(2, 3), (1, 2)]


def test_item_ids_from_different_restaurants_stay_separate(report_data):
    service, path, client = report_data
    path.write_text(json.dumps([
        {'restaurant_id': 1, 'status': 'Delivered', 'items': [{'menu_item_id': 1, 'name': 'Tea', 'quantity': 2}]},
        {'restaurant_id': 2, 'status': 'Delivered', 'items': [{'menu_item_id': 1, 'name': 'Tea', 'quantity': 3}]},
    ]))
    rows = service.get_most_ordered_items()
    assert [(row.restaurant_id, row.total_quantity) for row in rows] == [(2, 3), (1, 2)]


def test_item_renames_in_saved_orders_do_not_split_popularity(report_data):
    service, path, client = report_data
    path.write_text(json.dumps([
        {'restaurant_id': 1, 'status': 'Delivered', 'items': [{'menu_item_id': 1, 'name': 'Tea', 'quantity': 2}]},
        {'restaurant_id': 1, 'status': 'Delivered', 'items': [{'menu_item_id': 1, 'name': 'Green Tea', 'quantity': 3}]},
    ]))
    rows = service.get_most_ordered_items()
    assert len(rows) == 1
    assert rows[0].name == 'Tea'
    assert rows[0].total_quantity == 5


def test_current_menu_rename_does_not_change_popularity_label(report_data):
    service, path, client = report_data
    path.write_text(json.dumps([{'restaurant_id': 1, 'status': 'Delivered', 'items': [
        {'menu_item_id': 1, 'name': 'Tea', 'quantity': 2},
    ]}]))
    (path.parent / 'menu_items.json').write_text(json.dumps([
        {'id': 1, 'restaurant_id': 1, 'name': 'Renamed Tea'},
    ]))
    assert service.get_most_ordered_items()[0].name == 'Tea'


def test_removed_menu_item_stays_in_popularity_report(report_data):
    service, path, client = report_data
    path.write_text(json.dumps([{'restaurant_id': 1, 'status': 'Delivered', 'items': [
        {'menu_item_id': 1, 'name': 'Tea', 'quantity': 2},
    ]}]))
    (path.parent / 'menu_items.json').write_text('[]')
    rows = service.get_most_ordered_items()
    assert rows[0].name == 'Tea'
    assert rows[0].total_quantity == 2


def test_popularity_is_empty_without_orders(report_data):
    service, path, client = report_data
    assert service.get_most_ordered_items() == []


def test_popularity_read_does_not_create_a_missing_file(tmp_path):
    path = tmp_path / 'orders.json'
    assert ReportService(OrderRepository(path)).get_most_ordered_items() == []
    assert not path.exists()


def test_admin_can_read_most_ordered_items(report_data):
    service, path, client = report_data
    path.write_text(json.dumps([{'restaurant_id': 1, 'status': 'Delivered', 'items': [
        {'menu_item_id': 1, 'name': 'Tea', 'quantity': 2},
    ]}]))
    response = client.get('/reports/most-ordered-items', headers=sign_in(client, 'admin'))
    assert response.status_code == 200
    assert response.json() == [{'restaurant_id': 1, 'menu_item_id': 1, 'name': 'Tea', 'total_quantity': 2}]


@pytest.mark.parametrize('role', ['customer', 'owner', 'driver'])
def test_other_roles_cannot_read_most_ordered_items(report_data, role):
    service, path, client = report_data
    assert client.get('/reports/most-ordered-items', headers=sign_in(client, role)).status_code == 403


def test_popularity_requires_sign_in(report_data):
    service, path, client = report_data
    assert client.get('/reports/most-ordered-items').status_code == 401


def test_popularity_request_does_not_change_saved_orders(report_data):
    service, path, client = report_data
    path.write_text(json.dumps([{'restaurant_id': 1, 'status': 'Delivered', 'items': [
        {'menu_item_id': 1, 'name': 'Tea', 'quantity': 2},
    ]}]))
    before = path.read_bytes()
    assert client.get('/reports/most-ordered-items', headers=sign_in(client, 'admin')).status_code == 200
    assert path.read_bytes() == before


def test_popularity_route_is_documented(report_data):
    service, path, client = report_data
    operation = client.get('/openapi.json').json()['paths']['/reports/most-ordered-items']['get']
    assert 'quantity descending' in operation['description']
    assert {'200', '401', '403'} <= operation['responses'].keys()


def test_popularity_reflects_an_order_after_delivery(setup_checkout):
    client, folder, headers, carts, orders, menus, cart_repo, order_repo = setup_checkout
    placed = client.post('/checkout', headers=headers)
    assert placed.status_code == 201
    dependencies.user_service.repository.update(1, {'role': 'admin'})
    assert client.get('/reports/most-ordered-items', headers=headers).json() == []

    saved = order_repo.get_all()
    saved[0]['status'] = 'Delivered'
    (folder / 'orders.json').write_text(json.dumps(saved))

    response = client.get('/reports/most-ordered-items', headers=headers)
    assert response.status_code == 200
    assert response.json() == [{'restaurant_id': 1, 'menu_item_id': 1, 'name': 'Tea', 'total_quantity': 2}]
