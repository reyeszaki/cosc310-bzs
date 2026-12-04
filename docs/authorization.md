# M3 access checks

This audit uses main at `04e299d` and the M3 role requirements supplied by the team.
It also checks the open order, reporting and delivery PRs. Those PRs are not part
of this branch, so their features still need a final integration check after merging.

## Permissions

| Operation | Access and ownership | Status |
| --- | --- | --- |
| Health, static pages, API docs, restaurant and menu reads | Public | Already implemented; browsing stays public |
| Register and sign in | Public; registration always creates a customer | Already implemented; request bodies cannot set roles or IDs |
| Read/update own profile, change password, deactivate, log out | Any active signed-in user; account ID comes from the token | Already implemented |
| Read another user's profile | Admin only | Already implemented |
| Cart reads and changes, checkout | Customer only; customer ID comes from the token | Already implemented; added ID-spoofing regression tests |
| Customer order history and details | Customer only; own orders; another customer's order returns 404 | Already implemented |
| Create a restaurant | Owner or admin; owner-created restaurants belong to that owner | Already implemented |
| Edit/delete restaurant or menu items | Owner of that restaurant, or admin | Already implemented |
| Assign or remove restaurant ownership | Admin only; selected owner must be active | Already implemented |
| Read incoming restaurant orders | Assigned owner or admin | Added `GET /restaurants/{restaurant_id}/orders` and browser view |
| Cancel an eligible order | Own customer account | Pending #104; its code uses the authenticated customer ID |
| Update restaurant order status | Assigned owner or admin; existing state rules still apply | #104 currently permits admins only; owner access remains a handoff |
| Create deliveries and assign drivers | Assigned restaurant owner or admin | In open #106; not registered on main |
| Read deliveries | Own customer, assigned driver, assigned restaurant owner, or admin | In open #106; not registered on main |
| Update delivery progress | Assigned driver or admin; valid transitions only | In open #106; not registered on main |
| All three reports | Admin only; read-only | In open #105; not registered on main |

No manager role was added. The existing roles are customer, owner, driver and admin.
Static pages are public shells; private data and mutations require backend access
checks. Hiding a button alone never grants permission.

## What changed

Owners were blocked from reading incoming orders because `/orders` is a
customer-only history endpoint. The new restaurant order endpoint reuses
`RestaurantService.check_management_access` before reading that restaurant's
orders. Customer history and checkout keep their existing behavior.

Opening an assigned restaurant now shows its incoming orders. Other customers,
drivers and unrelated owners cannot read that queue. Logout clears the displayed
orders; a late response from the previous session is ignored. Management requests
that receive 401 now clear the expired session and hide management controls.
Cart and order OpenAPI entries also document 401 and 403 responses.

## Authentication behavior

Passwords are salted and hashed. Login returns a random bearer token; every
protected request reloads the account, so deactivation or role changes take effect
without another login. Public profile responses exclude password hashes.

Missing, unknown, revoked or inactive-account tokens return 401. A valid account
with the wrong role or restaurant ownership receives 403. Customer order reads
retain their existing 404 response for another customer's order.

Tokens are stored in memory. They have no timed expiry; they stop working after
logout, server restart, account deactivation, or another session's password change.
The current password-change request keeps its own token. This implementation does
not add JWTs or a new session system. The Docker backend still runs one worker.

## Demo and checks

Use `customer@demo.ca`, `owner@demo.ca`, `driver@demo.ca` or `admin@demo.ca`, each
with `demo1234`. The owner is assigned restaurant 1. See `management-access.md` for
seed setup; these changes do not replace accounts or change their passwords.

Run:

```bash
python -m pytest tests/test_authorization.py -q
python -m pytest -q
```

Each new test checks one permission or scenario. Fixtures use temporary accounts,
restaurants, carts and orders. Existing tests are unchanged. Browser checks use
temporary copies of demo data, rather than the committed records.

## Remaining integration work

- #104 owns cancellation and order transitions. Its status route still needs the
  restaurant ownership check before an owner can use it. Accept/reject behavior
  is not implemented on main and must be reconciled with that PR's state model.
- #106 owns delivery authorization. Recheck it after the reported duplicate-create,
  order-status synchronization and failed-save recovery problems are fixed.
  Its driver list currently shows assigned deliveries, not an unassigned offer queue.
- #105 already protects each report with the shared admin dependency. Keep those
  checks when integrating the reporting page; no calculation changes are needed here.
- Admin user listing/deactivation in #81 is not implemented on main. This branch
  does not add that separate management feature or claim the story is complete.
- Docker was unavailable locally. The two-image build and proxy flow still need
  verification in a Docker environment. Relative API URLs and bearer headers are
  unchanged, and both images copy the updated static files.

Relevant backlog items include #27 (incoming orders), #24 (orders), #46 (accounts),
#49 (restaurant management), #76 (courier), #81 (admin users), and #82/#84–#86
(admin restaurant/menu access). Existing management checks already satisfy the
access portion of the older CRUD stories. Issue and project statuses are unchanged;
new work is not Done until reviewed, merged and checked against its full criteria.
