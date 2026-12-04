import pytest

from app.api import dependencies
from app.repository.cart_repo import CartRepository
from app.repository.orders_repo import OrderRepository
from app.schema.cart_schema import CartItemCreate, CartItemUpdate
from tests.checkout_fixtures import second_customer_headers, setup_checkout


def test_empty_cart_keeps_its_id_when_reloaded(setup_checkout):
    client, _, headers, _, _, _, cart_repo, _ = setup_checkout
    cleared = client.delete('/cart/items', headers=headers).json()
    first = client.get('/cart', headers=headers).json()
    second = client.get('/cart', headers=headers).json()
    assert first['checkout_id'] == second['checkout_id'] == cleared['checkout_id']
    assert cart_repo.get_by_customer(1)['checkout_id'] == first['checkout_id']


def test_cart_reload_keeps_the_saved_checkout_id(setup_checkout):
    client, folder, headers, carts, _, _, cart_repo, _ = setup_checkout
    original = cart_repo.get_by_customer(1)
    carts.cart_repo = CartRepository(folder / 'carts.json')
    response = client.get('/cart', headers=headers)
    assert response.json()['checkout_id'] == original['checkout_id']
    assert carts.cart_repo.get_by_customer(1) == original


@pytest.mark.parametrize("old_id", [None, "legacy"])
def test_legacy_cart_gets_a_persisted_id_once(setup_checkout, old_id):
    client, _, headers, _, _, _, cart_repo, _ = setup_checkout
    cart = cart_repo.get_by_customer(1)
    if old_id is None:
        del cart['checkout_id']
    else:
        cart['checkout_id'] = old_id
    cart_repo.save(cart)
    first = client.get('/cart', headers=headers).json()
    saved = cart_repo.get_by_customer(1)
    second = client.get('/cart', headers=headers).json()
    assert first['checkout_id'] not in (None, 'legacy')
    assert first['checkout_id'] == second['checkout_id'] == saved['checkout_id']
    assert cart_repo.get_by_customer(1) == saved


def test_invalid_add_keeps_the_checkout_id(setup_checkout):
    client, _, headers, carts, _, _, cart_repo, _ = setup_checkout
    original = cart_repo.get_by_customer(1)
    with pytest.raises(LookupError):
        carts.add_item(1, CartItemCreate(restaurant_id=1, menu_item_id=999, quantity=1))
    assert cart_repo.get_by_customer(1) == original


def test_invalid_quantity_update_keeps_the_checkout_id(setup_checkout):
    client, _, headers, carts, _, _, cart_repo, _ = setup_checkout
    original = cart_repo.get_by_customer(1)
    with pytest.raises(LookupError):
        carts.update_quantity(1, 999, CartItemUpdate(quantity=3))
    assert cart_repo.get_by_customer(1) == original


def test_failed_total_validation_does_not_change_the_cart_id(setup_checkout):
    client, _, headers, carts, _, menu_repo, cart_repo, _ = setup_checkout
    cart = cart_repo.get_by_customer(1)
    original_id = cart['checkout_id']
    menu_repo.save([])
    with pytest.raises(LookupError):
        carts._save_cart(cart)
    assert cart['checkout_id'] == original_id
    assert cart_repo.get_by_customer(1)['checkout_id'] == original_id


def test_empty_cart_save_preserves_its_checkout_id(setup_checkout):
    client, _, headers, carts, _, _, cart_repo, _ = setup_checkout
    cart = carts._empty_cart(1)
    original_id = cart['checkout_id']
    saved = carts._save_cart(cart)
    assert saved.checkout_id == original_id
    assert cart_repo.get_by_customer(1)['checkout_id'] == original_id


def test_legacy_order_does_not_match_a_new_legacy_cart(setup_checkout):
    client, _, headers, carts, orders, _, cart_repo, order_repo = setup_checkout
    old_order = orders.create_order(1, 1, 'Old Cafe', 'Old Address', [], 0, 'legacy')
    old_record = order_repo.get_by_id(old_order.id)
    cart = cart_repo.get_by_customer(1)
    del cart['checkout_id']
    cart_repo.save(cart)
    response = client.post('/checkout', headers=headers)
    assert response.status_code == 201
    assert response.json()['id'] != old_order.id
    assert response.json()['total'] == 6.20
    assert len(order_repo.get_all()) == 2
    assert order_repo.get_by_id(old_order.id) == old_record


def test_ambiguous_legacy_retry_is_rejected(setup_checkout):
    client, _, headers, _, orders, _, cart_repo, _ = setup_checkout
    orders.create_order(1, 1, 'Old Cafe', 'Old Address', [], 0, 'legacy')
    original = cart_repo.get_by_customer(1)
    response = client.post('/checkout?checkout_id=legacy', headers=headers)
    assert response.status_code == 409
    assert cart_repo.get_by_customer(1) == original


def test_a_replacement_legacy_cart_gets_a_different_id(setup_checkout):
    client, _, headers, _, _, _, cart_repo, _ = setup_checkout
    cart = cart_repo.get_by_customer(1)
    del cart['checkout_id']
    cart_repo.save(cart)
    first = client.get('/cart', headers=headers).json()['checkout_id']
    assert client.post('/checkout', headers=headers).status_code == 201
    cart_repo.save(cart)
    second = client.get('/cart', headers=headers).json()['checkout_id']
    assert second != first


def test_order_routes_use_the_isolated_dependency(setup_checkout, monkeypatch):
    client, folder, headers, _, orders, _, _, _ = setup_checkout
    read = OrderRepository.get_all

    def read_isolated(repository):
        assert repository.data_path == folder / 'orders.json'
        return read(repository)

    monkeypatch.setattr(OrderRepository, 'get_all', read_isolated)
    assert dependencies.get_order_service() is orders
    placed = client.post('/checkout', headers=headers)
    assert placed.status_code == 201
    order_id = placed.json()['id']
    assert client.get('/orders', headers=headers).json() == [placed.json()]
    assert client.get('/orders/' + str(order_id), headers=headers).json() == placed.json()


def test_new_empty_cart_keeps_its_id_on_reload(setup_checkout, second_customer_headers):
    client, _, headers, _, _, _, cart_repo, _ = setup_checkout
    first = client.get('/cart', headers=second_customer_headers).json()
    second = client.get('/cart', headers=second_customer_headers).json()
    assert first['checkout_id'] is not None
    assert first['checkout_id'] == second['checkout_id']
    assert cart_repo.get_by_customer(2)['checkout_id'] == first['checkout_id']
