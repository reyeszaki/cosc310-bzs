from datetime import datetime, timezone

from app.schema.orders_schema import Order
from app.services.restaurant_service import RestaurantService

ORDER_TRANSITIONS = {
    "Placed": {"Preparing", "Cancelled"},
    "Preparing": {"Ready"},
    "Ready": {"Out for Delivery"},
    "Out for Delivery": {"Delivered"},
}


class OrderService:
    def __init__(self, repository):
        self.repository = repository

    def get_restaurant_orders(
        self, restaurant_id: int, user, restaurants: RestaurantService,
    ) -> list[Order]:
        restaurants.check_management_access(restaurant_id, user)
        return [
            Order(**order) for order in self.repository.get_all()
            if order["restaurant_id"] == restaurant_id
        ]

    def create_order(
        self,
        customer_id: int,
        restaurant_id: int,
        restaurant_name: str,
        address: str,
        items: list[dict],
        total: float,
        checkout_id: str,
    ) -> Order:
        fields = {
            "customer_id": customer_id,
            "checkout_id": checkout_id,
            "restaurant_id": restaurant_id,
            "restaurant_name": restaurant_name,
            "delivery_address": address,
            "items": items,
            "total": total,
            "status": "Placed",
            "created_at": datetime.now(timezone.utc).isoformat(),
        }
        return Order(**self.repository.create(fields))

    def find_checkout_order(self, customer_id: int, checkout_id: str) -> Order | None:
        order = self.repository.get_by_checkout(customer_id, checkout_id)
        return Order(**order) if order is not None else None

    def get_order(self, customer_id: int, order_id: int) -> Order:
        order = self.repository.get_by_id(order_id)
        if order is None or order["customer_id"] != customer_id:
            raise LookupError("Order not found")
        return Order(**order)

    def get_orders(self, customer_id: int) -> list[Order]:
        orders = []
        for order in self.repository.get_all():
            if order["customer_id"] == customer_id:
                orders.append(Order(**order))
        return orders

    def transition_order(self, order_id: int, new_status: str) -> Order:
        order = self.repository.get_by_id(order_id)
        if order is None:
            raise LookupError("Order not found")
        return self._transition(Order(**order), new_status)

    def cancel_order(self, customer_id: int, order_id: int) -> Order:
        order = self.get_order(customer_id, order_id)
        return self._transition(order, "Cancelled")

    def _transition(self, order: Order, new_status: str) -> Order:
        if new_status not in ORDER_TRANSITIONS.get(order.status, ()):
            raise ValueError(f"Cannot change order from {order.status} to {new_status}")

        saved_order = self.repository.update_status(
            order.id,
            new_status,
            expected_status=order.status,
        )
        if saved_order is None:
            raise LookupError("Order not found")
        return Order(**saved_order)
