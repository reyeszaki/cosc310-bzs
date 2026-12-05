# Reports

All three reports are available in the admin Reports section. They calculate
results from saved orders and do not change application data.

## Order counts by status

`GET /reports/orders-by-status` requires an active admin account and bearer token.
Guests or invalid tokens receive 401. Customers, owners and drivers receive 403.

The response is a list of counts from the current saved order statuses:

```json
[
  {"status": "Cancelled", "count": 1},
  {"status": "Delivered", "count": 3},
  {"status": "Placed", "count": 2}
]
```

Each order counts once, including cancelled orders. Results are sorted
alphabetically by the exact stored status. Statuses without orders are omitted,
and an empty or missing orders file returns `[]`. This avoids keeping a second
status list in reporting and works with future lifecycle statuses.

The report reads the existing order repository. It does not change orders or save
a report file. The router uses the existing order-service dependency so it reads
through the same repository instance as the order endpoints.

Sign in as an admin in the browser, scroll to Reports, and select Load Order
Counts. The page shows a message for empty results or a failed request. Signing
out hides the section and clears the results.

Run `python -m pytest tests/test_reports.py -q` for the reporting checks. Tests use
isolated repositories and temporary files.

## Revenue by restaurant

`GET /reports/revenue-by-restaurant` uses the same admin access rules.

```json
[
  {"restaurant_id": 1, "restaurant_name": "Original Cafe", "revenue": 18.6}
]
```

Only orders saved as `Delivered` contribute. The service adds each saved order
total in whole cents, matching checkout's monetary calculations, then returns the
sum in dollars. Current menu prices and current restaurant details are not read.

Results are grouped and sorted by restaurant ID, so renamed restaurants stay in
one group and different restaurants with the same name stay separate. The first
available saved restaurant name in file order labels each group. Older orders
without a name return null, and the page displays `Restaurant (#<id>)`. This still
works if the restaurant is renamed or removed. Restaurants without delivered
orders are omitted; empty or missing order data returns `[]`.

Use Load Restaurant Revenue in the admin Reports section. Empty results and errors
have their own message, and signing out clears the revenue results too. Reports
remain read-only; reporting does not mark an order delivered.

## Most-ordered menu items

`GET /reports/most-ordered-items` uses the same admin access rules.

```json
[
  {"restaurant_id": 1, "menu_item_id": 2, "name": "Tea", "total_quantity": 8}
]
```

Popularity uses delivered orders only, following the rule proposed before this
report was implemented. The available M3 screenshot does not specify eligibility;
confirm this rule against any additional original specification before submission.
Admin-only reporting access is also the policy used for this implementation.

The service adds quantities, not the number of orders containing an item. It
groups by restaurant ID and menu item ID, so matching names do not combine
different items. Results include every eligible group, sorted by total quantity
descending. Ties use restaurant ID ascending, then menu item ID ascending.

The first saved item name encountered in each group labels the result. Later
renames do not split the group, and removing an item from the current menu does
not remove its historical sales. No current menu data is needed. Empty or missing
order data returns `[]`.

Use Load Most-Ordered Items in the admin Reports section. Empty results and errors
are displayed, and signing out clears all three reports.

## Integration and review

The backend and frontend Dockerfiles already copy `app/` and `static/`, so no new
image configuration or dependencies are needed. The existing nginx setup forwards
report requests to the backend. The Docker images still need a final release build
and smoke test.

No matching reporting story or PR was found in the GitHub searches. A reporting
story covering these three reports can be added after approval. No issue or board
item was created or changed. The complete original specification and Project
Board contents were not available through the repository/GitHub tools used here.
