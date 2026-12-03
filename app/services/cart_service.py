
# add item, remove item, update quantity (to get a specific item and set its quantity), get/retrieve cart, clear cart
# all based on the different schemas we have for cart

from decimal import Decimal
from threading import RLock
from uuid import uuid4

from app.schema.cart_schema import Cart, CartItem, CartItemCreate, CartItemUpdate


# Cart edits and checkout share this lock in the API process.
cart_lock = RLock()


def cart_checkout_id(cart: dict) -> str | None:
    return cart.get("checkout_id")


class CartService:
    def __init__(
        self, cart_repo, menu_service, require_active_customer, restaurant_repo,
        find_checkout_order=None,
    ):
        self.cart_repo = cart_repo
        self.menu_service = menu_service
        self.require_active_customer = require_active_customer
        self.restaurant_repo = restaurant_repo
        self.find_checkout_order = find_checkout_order

    def get_saved_cart(self, customer_id: int) -> dict | None:
        with cart_lock:
            self.require_active_customer(customer_id)
            cart = self.cart_repo.get_by_customer(customer_id)
            if cart is not None and cart.get("checkout_id") in (None, "", "legacy"):
                # Persist once so a legacy cart has its own ID on reload and retry.
                cart["checkout_id"] = uuid4().hex
                self.cart_repo.save(cart)
            return cart

    def get_or_create_cart(self, customer_id: int) -> Cart:
        with cart_lock:
            cart = self.get_saved_cart(customer_id)

            if cart is None:
                cart = self._empty_cart(customer_id)
                self.cart_repo.save(cart)

            return self._cart_with_totals(cart)

    def add_item(self, customer_id: int, request: CartItemCreate) -> Cart:
        with cart_lock:
            self.require_active_customer(customer_id)
            cart = self._load_cart(customer_id)

            restaurant = self.restaurant_repo.get_by_id(request.restaurant_id)
            if restaurant is None:
                raise LookupError("Restaurant not found")
            if not restaurant["is_open"]:
                raise ValueError("Restaurant is closed")

            if cart["items"] and cart["restaurant_id"] != request.restaurant_id:
                raise ValueError("Cart items must be from the same restaurant")

            menu = self.menu_service.get_menu(request.restaurant_id)
            for menu_item in menu.items:
                if menu_item.id == request.menu_item_id:
                    break
            else:
                raise LookupError("Menu item not found")

            if not menu_item.is_available:
                raise ValueError("Menu item is unavailable")

            for item in cart["items"]:
                if item["menu_item_id"] == request.menu_item_id:
                    item["quantity"] += request.quantity
                    break
            else:
                cart["items"].append({
                    "menu_item_id": request.menu_item_id,
                    "quantity": request.quantity,
                })

            cart["restaurant_id"] = request.restaurant_id
            return self._save_cart(cart)

    def update_quantity(
        self, customer_id: int, menu_item_id: int, request: CartItemUpdate
    ) -> Cart:
        with cart_lock:
            self.require_active_customer(customer_id)
            cart = self._load_cart(customer_id)

            for item in cart["items"]:
                if item["menu_item_id"] == menu_item_id:
                    item["quantity"] = request.quantity
                    return self._save_cart(cart)

            raise LookupError("Item not found in cart")

    def remove_item(self, customer_id: int, menu_item_id: int) -> Cart:
        with cart_lock:
            self.require_active_customer(customer_id)
            cart = self._load_cart(customer_id)

            for index, item in enumerate(cart["items"]):
                if item["menu_item_id"] == menu_item_id:
                    del cart["items"][index]

                    if not cart["items"]:
                        cart["restaurant_id"] = None

                    return self._save_cart(cart)

            raise LookupError("Item not found in cart")

    def clear_cart(self, customer_id: int) -> Cart:
        with cart_lock:
            self.require_active_customer(customer_id)
            return self._save_cart(self._empty_cart(customer_id))

    def _empty_cart(self, customer_id: int) -> dict:
        return {"customer_id": customer_id, "restaurant_id": None, "items": [], "checkout_id": uuid4().hex}

    def _load_cart(self, customer_id: int) -> dict:
        cart = self.get_saved_cart(customer_id)
        if cart is None:
            return self._empty_cart(customer_id)
        if cart["items"] and self.find_checkout_order is not None:
            order = self.find_checkout_order(customer_id, cart_checkout_id(cart))
            if order is not None:
                raise ValueError("This cart already has an order. Retry checkout or clear the cart.")
        return cart

    def _save_cart(self, cart: dict) -> Cart:
        cart_with_totals = self._cart_with_totals(cart)
        if cart["items"]:
            cart["checkout_id"] = uuid4().hex
        cart_with_totals.checkout_id = cart_checkout_id(cart)
        self.cart_repo.save(cart)
        return cart_with_totals

    def _cart_with_totals(self, cart: dict) -> Cart:
        items = []
        subtotal = Decimal("0.00")

        if cart["items"]:
            menu = self.menu_service.get_menu(cart["restaurant_id"])
            menu_items = {item.id: item for item in menu.items}

            for entry in cart["items"]:
                item = menu_items.get(entry["menu_item_id"])
                if item is None:
                    raise LookupError("A cart item no longer exists on the menu")

                quantity = entry["quantity"]
                line_total = Decimal(str(item.price)) * quantity
                subtotal += line_total

                items.append(CartItem(
                    menu_item_id=item.id,
                    name=item.name,
                    unit_price=item.price,
                    quantity=quantity,
                    line_total=line_total,
                ))

        return Cart(
            customer_id=cart["customer_id"],
            restaurant_id=cart["restaurant_id"],
            checkout_id=cart_checkout_id(cart),
            items=items,
            subtotal=subtotal,
            total=subtotal,
        )
