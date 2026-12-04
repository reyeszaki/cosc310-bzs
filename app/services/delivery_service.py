from datetime import datetime, timezone

from app.repository.delivery_repo import DeliveryRepository
from app.schema.delivery_schema import Delivery
from app.services.orders_service import OrderService
from app.services.restaurant_service import RestaurantService
from app.services.users_service import UserService

DELIVERY_TRANSITIONS = {
    "Pending": {"Assigned"},
    "Assigned": {"Out for Delivery"},
    "Out for Delivery": {"Delivered"},
    "Delivered": set(),
}

ORDER_SYNC_STATUSES = {"Out for Delivery", "Delivered"}


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


class DeliveryService:
    def __init__(
        self,
        repository: DeliveryRepository,
        orders_service: OrderService,
        user_service: UserService,
        restaurant_service: RestaurantService,
    ) -> None:
        self.repository = repository
        self.orders_service = orders_service
        self.user_service = user_service
        self.restaurant_service = restaurant_service

    def _check_dispatch_access(self, user, restaurant_id: int) -> None:
        if user is None or not user.is_active:
            raise PermissionError("Active account required")
        if user.role == "admin":
            return
        if user.role == "owner":
            self.restaurant_service.check_management_access(restaurant_id, user)
            return
        raise PermissionError("Only restaurant owners or admins can manage deliveries")

    def _set_order_status(self, order_id: int, new_status: str) -> None:
        updated = self.orders_service.repository.update_status(order_id, new_status)
        if updated is None:
            raise LookupError(f"Order {order_id} not found")

    def _create_delivery_atomic(self, order_id: int, payload: dict) -> dict:
        with self.repository._lock:
            if self.repository.get_active_by_order_id(order_id) is not None:
                raise ValueError(f"Order {order_id} already has an active delivery")
            return self.repository.create(payload)

    def create_delivery(self, order_id: int, user) -> Delivery:
        raw_order = self.orders_service.repository.get_by_id(order_id)
        if raw_order is None:
            raise LookupError(f"Order {order_id} not found")

        self._check_dispatch_access(user, raw_order["restaurant_id"])

        if raw_order.get("status") != "Ready":
            raise ValueError(
                f"Order {order_id} must be Ready before creating a delivery (current status: {raw_order.get('status')})"
            )

        now = _now_iso()
        saved = self._create_delivery_atomic(
            order_id,
            {
                "order_id": order_id,
                "restaurant_id": raw_order["restaurant_id"],
                "customer_id": raw_order["customer_id"],
                "delivery_address": raw_order["delivery_address"],
                "driver_id": None,
                "status": "Pending",
                "created_at": now,
                "updated_at": now,
            },
        )
        return Delivery(**saved)

    def assign_driver(self, delivery_id: int, driver_id: int, user) -> Delivery:
        with self.repository._lock:
            current = self.repository.get_by_id(delivery_id)
            if current is None:
                raise LookupError(f"Delivery {delivery_id} not found")

            linked_order = self.orders_service.repository.get_by_id(current["order_id"])
            if linked_order is None:
                raise LookupError(f"Order {current['order_id']} not found")
            if linked_order.get("status") == "Cancelled":
                raise ValueError(f"Order {current['order_id']} is cancelled")

            self._check_dispatch_access(user, current["restaurant_id"])

            if current["status"] not in ("Pending", "Assigned"):
                raise ValueError(
                    f"Cannot assign or reassign a delivery in status {current['status']}"
                )

            driver = self.user_service.get_user(driver_id)
            if not driver.is_active:
                raise ValueError(f"Driver {driver_id} is inactive")
            if driver.role != "driver":
                raise ValueError(f"User {driver_id} does not have the driver role")

            updated = self.repository.update(
                delivery_id,
                {
                    "driver_id": driver_id,
                    "status": "Assigned",
                    "updated_at": _now_iso(),
                },
            )
            return Delivery(**updated)

    def update_status(self, delivery_id: int, new_status: str, user) -> Delivery:
        with self.repository._lock:
            current = self.repository.get_by_id(delivery_id)
            if current is None:
                raise LookupError(f"Delivery {delivery_id} not found")

            if user is None or not user.is_active:
                raise PermissionError("Active account required")

            is_assigned_driver = user.role == "driver" and current.get("driver_id") == user.id
            is_admin = user.role == "admin"
            if not (is_assigned_driver or is_admin):
                raise PermissionError(
                    "Only the assigned driver or an admin can update delivery status"
                )

            linked_order = self.orders_service.repository.get_by_id(current["order_id"])
            if linked_order is None:
                raise LookupError(f"Order {current['order_id']} not found")
            if linked_order.get("status") == "Cancelled":
                raise ValueError(f"Order {current['order_id']} is cancelled")

            # Recover cleanly if the delivery already transitioned but order sync failed.
            if (
                current["status"] == new_status
                and new_status in ORDER_SYNC_STATUSES
                and linked_order.get("status") != new_status
            ):
                self._set_order_status(current["order_id"], new_status)
                return Delivery(**current)

            if new_status not in DELIVERY_TRANSITIONS.get(current["status"], set()):
                raise ValueError(
                    f"Cannot transition delivery from {current['status']} to {new_status}"
                )

            if new_status == "Out for Delivery" and current.get("driver_id") is None:
                raise ValueError(
                    "A driver must be assigned before setting status to Out for Delivery"
                )

            updated = self.repository.update(
                delivery_id,
                {
                    "status": new_status,
                    "updated_at": _now_iso(),
                },
            )

            if new_status in ORDER_SYNC_STATUSES:
                self._set_order_status(current["order_id"], new_status)

            return Delivery(**updated)

    def get_delivery(self, delivery_id: int, user) -> Delivery:
        current = self.repository.get_by_id(delivery_id)
        if current is None:
            raise LookupError(f"Delivery {delivery_id} not found")

        if user is None or not user.is_active:
            raise PermissionError("Active account required")

        if user.role == "admin":
            return Delivery(**current)
        if user.role == "customer" and current["customer_id"] == user.id:
            return Delivery(**current)
        if user.role == "driver" and current.get("driver_id") == user.id:
            return Delivery(**current)
        if user.role == "owner":
            self._check_dispatch_access(user, current["restaurant_id"])
            return Delivery(**current)

        raise PermissionError("Not allowed to view this delivery")

    def list_deliveries(self, user) -> list[Delivery]:
        if user is None or not user.is_active:
            raise PermissionError("Active account required")

        rows = self.repository.get_all()
        if user.role == "admin":
            return [Delivery(**row) for row in rows]
        if user.role == "customer":
            return [Delivery(**row) for row in rows if row["customer_id"] == user.id]
        if user.role == "driver":
            return [Delivery(**row) for row in rows if row.get("driver_id") == user.id]
        if user.role == "owner":
            owned_ids = {
                r.id
                for r in self.restaurant_service.list_restaurants()
                if r.owner_id == user.id
            }
            return [Delivery(**row) for row in rows if row["restaurant_id"] in owned_ids]

        raise PermissionError("Not allowed to list deliveries")