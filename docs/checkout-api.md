Checkout and orders - backend integration

This adds checkout and order handling to our project. It uses the account authentication code and the cart service from PR #91.

To register the routes in app/main.py:
    from app.api.routers import orders_routers
    app.include_router(orders_routers.router)

This integration includes the cart price conversion in _cart_with_totals:
    line_total = Decimal(str(item.price)) * quantity

The order repository creates data/orders.json when it first saves an order.
Do not overwrite an existing orders file with an empty file.

Endpoints:
    POST /checkout?checkout_id=<cart version> (bearer token, no request body)
    GET /orders
    GET /orders/{order_id}

## Restaurant names in order history

New orders store the restaurant name at checkout alongside its ID. The order
confirmation and history show that saved name after a restaurant is renamed or
removed. Older orders without a saved name display `Restaurant #<id>`.

## Checkout recovery

Checkout validates the current cart and saves the order before clearing the cart.
If the order save fails, the cart is kept. If the order saves but the cart clear
fails, checkout returns a server error. Retrying with that cart returns the
existing order and finishes clearing the cart. Item edits on a cart that already
has an order return a conflict until the customer retries checkout or clears it.

The cart response includes a checkout ID that changes whenever the cart is
edited. The customer page sends the ID it displayed and keeps it for retries
after an uncertain response. The API returns an existing order for that ID
without clearing a replacement cart. If the cart changed before an order was
saved, checkout returns a conflict and the customer can review the new cart.
Older API callers can omit the ID to check out the current cart. Existing carts without an ID can still be checked out. Orders saved
before checkout IDs were introduced cannot be matched to a leftover cart
automatically.

Cart writes and the checkout workflow share a lock in the API process. Use a
single API process with this JSON storage. The cart and order files are separate,
so they can temporarily disagree after a failed clear. Checkout without an ID returns a conflict if the cart is already empty. A newly filled cart can place a new order,
even if it contains the same items.

See the PR verification update below for the checks run on this integration.

AI provenance: We used OpenAI Codex to help develop the checkout and order features, including generating draft code.

PR verification update: 54 local tests pass, including 8 in tests/test_checkout.py.
These use isolated files and TestClient; they include persistence reloading,
price changes, snapshots, ownership, validation and save/clear failures.
No separate server restart or browser walkthrough was run. This feature depends
on cart PR #91; integrate that first. The cart price conversion is included here.


## Customer page walkthrough

1. Start the app with `python -m uvicorn app.main:app --reload` and open `/`.
2. Create a customer account, then sign in with that email and password.
3. Save your profile and delivery address in Customer Account.
4. Open an available restaurant and use Add to Cart beside an available item.
5. Update quantities or remove items in Your Cart. The displayed total comes from the backend.
6. Select Place Order. The page displays the saved order and reloads the cart and orders.
7. Refresh the page to restore the session, or sign out to invalidate the token.

The token is stored in sessionStorage for this browser tab. Passwords are not stored.
After a server restart, sign in again because server-side sessions are in memory.
Order history is displayed newest first. Deactivation is available in Customer Account.
Existing restaurant/menu management controls remain as before; their backend role
permissions still need separate work. Hiding a frontend control is not authorization.

Frontend verification: all 58 existing pytest tests pass. A headless Chrome check
using temporary storage passed registration, invalid login, sign-in, address saving,
cart additions and quantity updates, unavailable-item controls, mixed-restaurant
rejection, checkout, order display, page refresh and logout, with no page errors.
A full server restart was not tested for this change.
