# Restaurant and menu access

Public visitors and customers can browse restaurants and menus. Management actions
require an active owner or admin account.

- Customers cannot create, update or delete restaurants or menu items.
- Owners can create restaurants, which are assigned to them automatically.
- Owners can edit/delete only their own restaurants and menu items.
- Admins can manage all restaurants and assign or remove an owner.
- An old restaurant without an owner_id can be managed only by an admin until assigned.

The frontend sends the bearer token with management requests and shows controls
based on the signed-in role and restaurant owner_id. The backend checks access too,
so calling the API directly cannot bypass these rules. The service also checks
permissions before saving changes.

## Incoming orders

Opening a restaurant shows its incoming orders to its assigned owner or an admin.
The API is `GET /restaurants/{restaurant_id}/orders`. It reuses the restaurant
ownership check; customers and drivers cannot access this queue. Changing an order's
status is separate work in the order-lifecycle PR.

## Assign an owner

Sign in as an admin and open a restaurant. Enter an existing active owner account's
ID in the owner form and select Save Owner. Leave the field blank to remove the owner.

The API is `PUT /restaurants/{restaurant_id}/owner`:

```json
{"owner_id": 2}
```

Only this endpoint can change ownership. Normal restaurant creation/update bodies
cannot set owner_id. A customer's profile update cannot change their role either.

## Demo accounts

Use the accounts from `scripts/seed_users.py` and the shipped `data/users.json`:

- Owner: `owner@demo.ca`, password `demo1234` (user ID 2).
- Admin: `admin@demo.ca`, password `demo1234` (user ID 4).
- Customer: `customer@demo.ca`, password `demo1234`.
- Driver: `driver@demo.ca`, password `demo1234`.

The owner can immediately edit Ichiraku Ramen (restaurant ID 1) and its menu.
Bella Napoli is unassigned, so only the admin can manage it until an owner is
assigned. Public registration still creates customers; there is no public role
selector or promotion endpoint.

Run `python -m scripts.seed_users` from the project root to create missing demo
accounts. Existing emails are left unchanged. If your local IDs differ from the
shipped data, use the admin owner form to assign the intended account. Use these
shared credentials only for the course demo.

## Responses and checks

- 401: missing/invalid token or deactivated account.
- 403: wrong role, another owner's restaurant, or invalid owner access.
- 404: restaurant or selected owner account does not exist.
- 409: the selected account is not an owner.
- 422: invalid input, or an attempt to set ownership through the normal item/details request.

Run `python -m pytest tests/test_management_permissions.py -q` for the access tests.
They use temporary storage and cover guests/customers, owners, admins, deactivated
accounts, ownership assignment, role/ownership injection and direct service calls.
Existing restaurant/menu CRUD tests run as an admin; they still check their original
success, validation and storage behavior.

Run `python -m pytest tests/test_demo_management.py -q` to check the shipped demo
accounts and initial ownership. Each case checks a specific behavior.

The reconciliation checks use temporary copies of the shipped accounts and data,
so testing does not change the demonstration records.
