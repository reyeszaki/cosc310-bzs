# BZS — Food Delivery App

Team BZS's COSC 310 food-delivery application (Milestone 3 release). Customers order from restaurants, owners and admins manage restaurants and orders, drivers complete deliveries, and admins view reports. A browser frontend talks to a FastAPI backend that stores data in JSON files.

## Milestone 3: Dockerized release (`m3-release`)

### Run from the submitted images (no build needed)

Requires Docker Desktop (or Docker Engine with Compose v2).

1. Download `backend-m3.tar` and `frontend-m3.tar` (links are in the Canvas submission).
2. Load the images:

   ```
   docker load -i backend-m3.tar
   docker load -i frontend-m3.tar
   ```

3. From the repository root (or `docs/milestone3/`), start both containers:

   ```
   docker compose up --no-build
   ```

4. Open the app at **http://127.0.0.1:8080**. The API runs at http://127.0.0.1:8000, with interactive OpenAPI docs at http://127.0.0.1:8000/docs.
5. Stop with `Ctrl+C`, then `docker compose down`. Running `down` resets the app to the original demo data.

### Demo accounts (password for all: `demo1234`)

| Role | Email | Notes |
|---|---|---|
| Customer | `customer@demo.ca` | Has a saved delivery address |
| Owner | `owner@demo.ca` | Owns restaurant 1 (Ichiraku Ramen) |
| Driver | `driver@demo.ca` | |
| Admin | `admin@demo.ca` | Order status, deliveries and reports |

### Standard fulfillment scenario

1. **Customer:** open Ichiraku Ramen, add items to the cart, check out. The order is **Placed**.
2. **Owner:** open Ichiraku Ramen to see it under **Incoming Orders**.
3. **Admin:** move the order to **Preparing**, then **Ready**. Create a delivery and assign `driver@demo.ca`.
4. **Driver:** set the delivery to **Out for Delivery**, then **Delivered**. The order becomes **Delivered**.
5. **Admin:** the reports show the delivered order (status counts, revenue by restaurant, most-ordered items).

### Build from source (optional)

```
docker compose build
docker compose up
```

### Automated tests

```
pip install -r requirements.txt
python -m pytest
```


## Milestone 1 scope (original vertical slice)

- View restaurants; search names and filter by cuisine and open/closed status.
- View a selected restaurant's details and menu.
- Create, edit, open/close, and delete restaurants.
- Add, edit, and delete menu items; change price, category, and availability.
- Filter menus by category, including empty results and unavailable items.
- Validate requests through the API.
- Preserve successful changes across application restarts.

Milestones 2 and 3 added accounts and roles, cart, checkout, the order lifecycle, delivery management and reporting (see the sections below). Payments are out of scope.

## Requirements and setup

- Python 3.14 (verified locally with 3.14.0).
- Git and the Python packages pinned in `requirements.txt`.
- A current browser.

```bash
git clone https://github.com/reyeszaki/cosc310-bzs.git
cd cosc310-bzs
python3 -m venv .venv
```

Activate the virtual environment:

```bash
# macOS / Linux
source .venv/bin/activate
```

```powershell
# Windows PowerShell
.\.venv\Scripts\Activate.ps1
```

Then install dependencies:

```bash
python --version
python -m pip install -r requirements.txt
```

Each team member uses their own virtual environment; do not commit it.

## Run the application

From the project root, with the environment active:

```bash
python -m uvicorn app.main:app --reload
```

- Browser frontend: [http://127.0.0.1:8000/](http://127.0.0.1:8000/)
- Interactive API documentation: [http://127.0.0.1:8000/docs](http://127.0.0.1:8000/docs)
- OpenAPI schema: [http://127.0.0.1:8000/openapi.json](http://127.0.0.1:8000/openapi.json)
- Health check: [http://127.0.0.1:8000/health](http://127.0.0.1:8000/health)

Keep the terminal running; press Ctrl+C to stop. The frontend uses relative API URLs on the same server. Open the server URL rather than opening `static/index.html` directly. No separate frontend build or CORS configuration is needed.

## API contract

| Method | Path | Result |
| --- | --- | --- |
| GET | `/health` | 200: `{"status":"ok"}` |
| GET | `/restaurants` | 200: restaurant array; optional `search`, `cuisine`, `is_open` |
| POST | `/restaurants` | 201: created restaurant |
| GET | `/restaurants/{restaurant_id}` | 200: restaurant details |
| PUT | `/restaurants/{restaurant_id}` | 200: updated restaurant; all editable fields required |
| DELETE | `/restaurants/{restaurant_id}` | 200: deleted restaurant |
| GET | `/restaurants/{restaurant_id}/menu` | 200: `{"restaurant_id":1,"items":[...]}`; optional `category` |
| POST | `/restaurants/{restaurant_id}/menu/items` | 201: created menu item |
| PUT | `/restaurants/{restaurant_id}/menu/items/{item_id}` | 200: updated item; all editable fields required |
| DELETE | `/restaurants/{restaurant_id}/menu/items/{item_id}` | 204: empty response |

Restaurant POST/PUT bodies require `name`, `cuisine`, `address`, and `is_open`. IDs are integers assigned by the server. Restaurant text fields require at least one character; whitespace-only values are not rejected by the current model. PUT retains the restaurant ID used by its menu.

```json
{"name":"Review Cafe","cuisine":"Cafe","address":"10 Main St","is_open":true}
```

Menu POST bodies require `name`, `description`, `price`, and `category`; `is_available` defaults to true. Prices must be positive with at most two decimal places and ten total digits. Responses include `id` and the owning `restaurant_id`; prices are JSON numbers displayed to two decimal places by the frontend.

```json
{"name":"Chef's Tea","description":"Hot green tea","price":3.25,"category":"drinks","is_available":true}
```

Menu PUT sends all five editable fields: `name`, `description`, `price`, `category`, and `is_available`. To change the price, include the other current values too. Missing fields, nulls, unknown fields, and ID changes are rejected. Restaurant bodies also reject unknown fields.

Restaurant search matches a name substring; cuisine matches the full cuisine. Menu category matches the full category. Text filters ignore case and surrounding spaces; blank text means no filter. Restaurant filters combine with AND. Omit `is_open` for all statuses; use `true` or `false` to filter. Empty results return an empty array (inside `items` for menus). Unavailable menu items remain visible.

Missing restaurants/items and cross-restaurant item requests return 404 with a `detail` message. Invalid bodies, boolean filters, or noninteger IDs return 422 with validation details. A menu request for a nonexistent restaurant or item returns 404. Remove menu items before deleting their restaurant; restaurant deletion currently does not remove or block existing menu items.

See [restaurant API details](docs/restaurant-api.md) and [menu API details](docs/menu-api.md).

## Architecture and storage

```text
Browser: static/index.html + static/app.js
    → registered FastAPI route
    → service
    → repository
    → data/restaurants.json or data/menu_items.json
```

`app/main.py` registers the restaurant and menu routers before mounting static content at `/`. Data paths resolve relative to source files. Static hosting uses the `static` directory relative to the working directory, so start the server from the project root. `app/api/restaurant_routes.py` contains an older router; `app/main.py` uses `app/api/routers/restaurant_routers.py`.

Restaurant records contain `id`, `name`, `cuisine`, `address`, and `is_open`. Menu items contain their own globally assigned `id` plus `restaurant_id`, `name`, `description`, `price`, `category`, and `is_available`. There is no separate menu ID or CSV source. A restaurant with no matching items has an empty menu. The UI loads backend data rather than embedding a separate restaurant/menu list.

Menu and restaurant writes save directly to JSON. Menu storage was simplified to match the restaurant repository; it no longer uses a file lock or atomic replacement. Avoid overlapping edits and keep backups in case a write is interrupted. **Use one server worker**; JSON storage is not a multi-process database or a transaction system across files. The restaurant JSON file must exist; menu storage can initialize on first add. IDs use the current maximum plus one and can be reused after deletion, so they are unsuitable as permanent order references without further work. Keep storage writable and retain backups of any data you need.

Tests inject temporary repository paths so writes do not change the committed demo data. For direct repository use, both repositories accept a `data_path` argument.

## Tests and continuous integration

```bash
python -m pytest -q
```

The current suite has 267 tests covering accounts and authorization, restaurants and menus, cart, checkout recovery, order lifecycle, delivery, reports and end-to-end workflows. Menu tests use temporary files and straightforward test functions like the restaurant tests. They check saved JSON and reload it through new repository objects.

[GitHub Actions](.github/workflows/pytest.yml) runs pytest on Python 3.10 for pushes to `main` and pull requests targeting `main`. Local setup uses Python 3.14.0. The existing Starlette/httpx TestClient deprecation warning remains.

## Integration issues for team review

- Some frontend errors are not displayed, and item text containing apostrophes can break the Edit Item button.
- Restaurant deletion can leave menu items behind. Since IDs can be reused, remove a restaurant's menu items before deleting it.
- Restaurant writes are not protected against overlapping requests or failed writes.
- Restaurant validation allows whitespace-only text. User-provided frontend text is inserted into HTML without escaping.

These issues remain for the owners to review; the documentation update does not change their implementation.

## Manual end-to-end walkthrough

These steps write to JSON. Use a disposable project copy if you want to keep the seed data unchanged.

1. Start the app and open `/`. Confirm the seeded restaurants appear. Filter by `ramen`, cuisine `Japanese`, and `Open Only`; reset and try a name with no matches.
2. Create `Review Cafe`, cuisine `Cafe`, address `10 Main St`, status Open. Find it by name, then click **View Details & Menu**. Confirm details and an empty menu.
3. Click **Edit Info**, change the name to `Updated Review Cafe` and status to Closed, then save. Confirm details changed and search with `Closed Only`. Use **Set Open** to verify the status toggle.
4. Add `Green Tea`, description `Hot green tea`, price `3.25`, category `drinks`. Click **Edit Item**, change price to `4.50` and availability to No, and update. Confirm the price and unavailable status remain visible.
5. Filter the menu with ` DRINKS `, then `mains`, then **Show All Items**. Expect the item, an empty result, then the item again.
6. In `/docs`, try a missing restaurant ID (404), an empty restaurant name (422), and item price `0` (422); confirm valid data stays unchanged.
7. Stop and restart the server, refresh the browser, find the restaurant again, and verify its edited details and menu values persisted.
8. Delete the demo menu item, then delete the demo restaurant. Confirm it disappears from the list. Run the test command above.

## Project files and handoff

| Path | Purpose |
| --- | --- |
| `app/main.py` | FastAPI entry point, router registration, static hosting |
| `static/` | Browser interface and API calls |
| `app/api/routers/` | Restaurant and menu HTTP routes |
| `app/schema/` | Pydantic request/response models |
| `app/services/` | Search, management, and ownership rules |
| `app/repository/` | JSON reads and persistent writes |
| `data/` | Fictional seed restaurants and menu items |
| `tests/` | Restaurant and menu pytest tests |
| `.github/workflows/pytest.yml` | Continuous integration |
| `docs/` | API documentation and AI provenance |
| `scrum/team-agreement.md` | Team agreement |

See [PROVENANCE.md](docs/PROVENANCE.md) for how AI was used.


## M0 submission

Milestone 0 established the backend foundation: the FastAPI application, health endpoint, restaurant list, Pydantic restaurant model, JSON storage, and pytest/GitHub Actions setup.

The M0 submitted version is identified by the [`foundation-gate`](https://github.com/reyeszaki/cosc310-bzs/tree/foundation-gate) tag. This tag preserves the M0 version separately from later milestone work and must not be moved or overwritten.

## M1 submission

One team member submits a PDF to the Canvas group assignment containing:

1. Repository URL, with teaching-team access verified before the deadline.
2. GitHub Project Board URL, with the required workflow columns and user stories/issues.
3. URL of the immutable tag or release named `m1-vertical-slice`.
4. The full commit SHA referenced by that tag.
5. Contribution percentages for each team member, totaling 100% and agreed by everyone.

Before selecting the final commit, complete teammate review, integrate approved changes, confirm CI, and include actual scrum meeting notes under `scrum/` using the course sprint-planning template. All contributors must confirm the shared `docs/PROVENANCE.md` uses the required course fields and labels for their AI-influenced artifacts. A progress note alone is not a replacement for meeting records.

Create the submission tag only after choosing the final reviewed version. Do not move or overwrite the submitted tag after the deadline. If a revision is required, the assignment specifies a new tag named `milestone1-r1`. The tag identifies the assessed version; later work does not alter the original submission.

## Checkout and initial orders

Authenticated customers can use POST `/checkout`, GET `/orders` and GET
`/orders/{order_id}`. Checkout validates the saved cart against current menu data,
saves an order snapshot, then clears the cart. See `docs/checkout-api.md` for setup
and limitations. The customer interface supports account creation/sign-in, profile
and address updates, cart editing, checkout and saved orders.

## Restaurant and menu permissions

Sign in as an owner to manage your assigned restaurants, or as an admin to manage
all restaurants and assign owners. Customers can browse and order but cannot edit
restaurant/menu data. Public registration creates customer accounts only.
See `docs/management-access.md` for local manager setup, API rules and test steps.

Owners and admins can also view incoming orders when opening a restaurant they
manage. Customer order history stays private to the signed-in customer. See
[the M3 access audit](docs/authorization.md) for the permission matrix and tests.

### Demo accounts

PR #100 provides these accounts in `data/users.json`. All four use `demo1234`:

| Role | Email |
| --- | --- |
| Customer | `customer@demo.ca` |
| Owner | `owner@demo.ca` |
| Driver | `driver@demo.ca` |
| Admin | `admin@demo.ca` |

Sign in as `owner@demo.ca` to manage Ichiraku Ramen (restaurant 1), which is
assigned to owner ID 2. The admin can manage every restaurant. Customers and drivers
can browse but cannot change restaurants or menus.

To create missing demo accounts, run this from the project root:

```bash
python -m scripts.seed_users
```

This runs `scripts/seed_users.py`, skips existing emails, and does not reset their
passwords or roles. The shipped data assigns the owner ID 2; if you use different
user data, an admin can assign the correct owner through the UI. These accounts
are for the course demo only.


## Reporting

Admins can load all three reports in Reports on the main page:

- `GET /reports/orders-by-status`: counts by current status, including cancelled orders.
- `GET /reports/revenue-by-restaurant`: saved revenue from delivered orders only.
- `GET /reports/most-ordered-items`: delivered item quantities, highest first.

Reports read saved orders without changing them. Empty data returns an empty list.
See [reporting API notes](docs/reports-api.md) for access rules, historical labels,
and tie handling. Run `python -m pytest tests/test_reports.py -q` for report tests.
