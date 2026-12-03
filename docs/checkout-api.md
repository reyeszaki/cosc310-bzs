# Checkout and orders

The customer page uses these authenticated endpoints:

- `POST /checkout?checkout_id=<cart version>` places an order or recovers a saved checkout. No request body is needed.
- `GET /orders` returns the customer's orders.
- `GET /orders/{order_id}` returns one of the customer's orders.

Checkout checks the active customer, delivery address, restaurant, quantities,
and current menu availability and prices. It calculates the total on the backend,
saves the order, then clears the cart. The order repository creates
`data/orders.json` on the first successful save; do not replace existing orders
with an empty file.

## Cart IDs and retries

Each cart has a saved checkout ID. Reading a cart again keeps that ID, including
when the cart is empty. Successful item edits change the ID after validation.
A rejected edit does not replace an existing valid ID. Clearing the cart starts
a fresh empty cart with a new ID.

Carts without an ID, or with the old shared `legacy` value, receive a unique ID
on their first service read. That one-time update is saved so reloading the cart
or restarting the server keeps the same ID.

The customer page sends the displayed ID and keeps it for retries after a network
or server error. If saving fails, the cart remains. If saving succeeds but clearing
fails, a retry returns the saved order and finishes clearing that cart. Item edits
on an already ordered cart return 409 until the customer retries or clears it.
A retry for an older saved order does not clear a replacement cart. An outdated ID
without a saved order returns 409 so the customer can review the current cart.

Older callers can omit the ID to check out the current nonempty cart. An empty
cart returns 409. A newly filled cart can place another order with the same items.

## Historical orders

New orders save the restaurant name, item details, prices and delivery address.
Later edits or restaurant removal do not rewrite those snapshots. Orders without
a saved restaurant name display `Restaurant #<id>`.

Orders with `checkout_id: "legacy"` remain available in history, but cannot safely
identify a particular cart for recovery. They are not used for automatic retry
matching. A retry that explicitly sends `legacy` returns 409; refresh the cart
before placing a new order. Orders from before checkout IDs were introduced also
cannot be matched automatically. Check history before retrying an old checkout.

## Storage and lifecycle handoff

Cart edits and checkout share a lock within one API process. Order reads and writes
use the same reentrant repository lock, so `create()` can call the protected
`get_all()` without deadlocking. Writes still use a temporary file and replacement.
These locks do not coordinate separate processes or separate repository instances.
Use a single API process with this JSON storage.

Cart and order files are not one transaction. Recovery handles a saved order with
a failed cart clear, but cannot guarantee recovery from every disk failure. The
browser's pending retry ID is held in memory and does not survive a page reload.

Main and the open PRs checked during this review do not provide
`OrderRepository.update(order_id, fields)`. That remains a dependency for the
Order Lifecycle task. Its implementation should use the same repository lock and
atomic replacement, preserving checkout IDs and historical fields. No lifecycle
or status-transition behavior is added here.

## Checks

Run `python -m pytest -q` for the complete suite. Checkout fixtures use temporary
users, restaurants, menus, carts and orders. Regression tests cover ID preservation,
legacy carts and orders, retry recovery, duplicate prevention, stale cart versions,
historical snapshots, dependency isolation, and concurrent repository reads/writes.

Start the app with `python -m uvicorn app.main:app --reload`. Sign in, save an
address, add an available item, and place an order. The confirmation and history
show the saved order. Browser tokens are stored in sessionStorage; server sessions
are in memory, so sign in again after restarting the server.
