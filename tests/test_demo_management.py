import json
from pathlib import Path
import shutil

import pytest
from fastapi.testclient import TestClient

from app.api import dependencies
from app.api.routers import menu_routers, restaurant_routers
from app.main import app
from app.repository.menu_repo import MenuRepository
from app.repository.restaurant_repo import RestaurantRepository
from app.repository.users_repo import UserRepository
from app.services.menu_service import MenuService
from app.services.restaurant_service import RestaurantService
from scripts.seed_users import DEMO_PASSWORD, seed


@pytest.fixture
def demo_data(tmp_path, monkeypatch):
    source = Path(__file__).resolve().parents[1] / 'data'
    for filename in ('users.json', 'restaurants.json', 'menu_items.json'):
        shutil.copyfile(source / filename, tmp_path / filename)
    users = UserRepository(tmp_path / 'users.json')
    restaurants = RestaurantRepository(tmp_path / 'restaurants.json')
    menus = MenuRepository(tmp_path / 'menu_items.json')
    monkeypatch.setattr(dependencies.user_service, 'repository', users)
    monkeypatch.setattr(dependencies.user_service, '_sessions', {})
    monkeypatch.setattr(restaurant_routers, 'service', RestaurantService(restaurants))
    monkeypatch.setattr(menu_routers, 'service', MenuService(menus, restaurants))
    with TestClient(app) as client:
        yield client, users, restaurants, menus


def login(client, email):
    response = client.post('/auth/login', json={'email': email, 'password': DEMO_PASSWORD})
    assert response.status_code == 200
    return {'Authorization': 'Bearer ' + response.json()['access_token']}


@pytest.mark.parametrize('role', ['customer', 'owner', 'driver', 'admin'])
def test_shipped_demo_account_can_sign_in(demo_data, role):
    client, users, restaurants, menus = demo_data
    response = client.post('/auth/login', json={
        'email': role + '@demo.ca', 'password': DEMO_PASSWORD,
    })
    assert response.status_code == 200
    assert response.json()['user']['role'] == role


def test_shipped_restaurant_belongs_to_demo_owner(demo_data):
    client, users, restaurants, menus = demo_data
    owner = users.get_by_email('owner@demo.ca')
    assert owner['id'] == 2
    assert restaurants.get_by_id(1)['owner_id'] == owner['id']


def test_demo_owner_can_edit_assigned_restaurant_without_admin_setup(demo_data):
    client, users, restaurants, menus = demo_data
    headers = login(client, 'owner@demo.ca')
    restaurant = restaurants.get_by_id(1)
    fields = {key: restaurant[key] for key in ('name', 'cuisine', 'address', 'is_open')}
    fields['name'] = 'Updated Ichiraku Ramen'
    response = client.put('/restaurants/1', headers=headers, json=fields)
    assert response.status_code == 200
    assert restaurants.get_by_id(1)['name'] == fields['name']
    assert restaurants.get_by_id(1)['owner_id'] == 2


def test_demo_owner_can_edit_assigned_menu(demo_data):
    client, users, restaurants, menus = demo_data
    headers = login(client, 'owner@demo.ca')
    item = menus.get_by_restaurant(1)[0]
    fields = {key: item[key] for key in ('name', 'description', 'price', 'category', 'is_available')}
    fields['price'] = 9.50
    response = client.put('/restaurants/1/menu/items/' + str(item['id']), headers=headers, json=fields)
    assert response.status_code == 200
    assert menus.get_by_restaurant(1)[0]['price'] == 9.50


@pytest.mark.parametrize('email', ['customer@demo.ca', 'driver@demo.ca'])
def test_demo_non_manager_cannot_edit_restaurant(demo_data, email):
    client, users, restaurants, menus = demo_data
    headers = login(client, email)
    before = restaurants.get_all()
    response = client.delete('/restaurants/1', headers=headers)
    assert response.status_code == 403
    assert restaurants.get_all() == before


def test_demo_owner_cannot_edit_unassigned_restaurant(demo_data):
    client, users, restaurants, menus = demo_data
    headers = login(client, 'owner@demo.ca')
    before = restaurants.get_all()
    assert client.delete('/restaurants/2', headers=headers).status_code == 403
    assert restaurants.get_all() == before


def test_demo_admin_can_edit_unassigned_restaurant(demo_data):
    client, users, restaurants, menus = demo_data
    headers = login(client, 'admin@demo.ca')
    assert client.delete('/restaurants/2', headers=headers).status_code == 200
    assert restaurants.get_by_id(2) is None


def test_existing_seed_leaves_shipped_accounts_unchanged(demo_data):
    client, users, restaurants, menus = demo_data
    before = users.data_path.read_text()
    assert seed(users) == []
    assert users.data_path.read_text() == before
