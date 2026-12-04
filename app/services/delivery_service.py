from datetime import datetime, timezone
import json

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


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


class DeliveryService:
    def __init__(
        self,
        repository: DeliveryRepository,
        orders_service: OrderService,
        user_service: UserService,
        restaurant_service: RestaurantService | None = None,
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
            if self.restaurant_service is None:
                raise PermissionError("Restaurant ownership check unavailable")
            self.restaurant_service.check_management_access(restaurant_id, user)
            return
        raise PermissionError("Only restaurant owners or admins can manage deliveries")

    def _set_order_status(self, order_id: int, new_status: str) -> None:
        repo = self.orders_service.repository
        with repo._lock:
            orders = repo.get_all()
            for order in orders:
                if order["id"] == order_id:
                    order["status"] = new_status
                    repo.data_path.parent.mkdir(parents=True, exist_ok=True)
                    temp_path = repo.data_path.with_suffix(".tmp")
                    with temp_path.open("w", encoding="utf-8") as target:
                        json.dump(orders, target, indent=2, allow_nan=False)
                    temp_path.replace(repo.data_path)
                    return
            raise LookupError(f"Order {order_id} not found")

    def create_delivery(self, order_id: int, user) -> Delivery:
        raw_order = self.orders_service.repository.get_by_id(order_id)
        if raw_order is None:
            raise LookupError(f"Order {order_id} not found")

        self._check_dispatch_access(user, raw_order["restaurant_id"])

        if raw_order.get("status") != "Ready":
            raise ValueError(
                f"Order {order_id} must be Ready before creating a delivery (current status: {raw_order.get('status')})"
            )

        if self.repository.get_active_by_order_id(order_id) is not None:
            raise ValueError(f"Order {order_id} already has an active delivery")

        now = _now_iso()
        saved = self.repository.create({
            "order_id": order_id,
            "restaurant_id": raw_order["restaurant_id"],
            "customer_id": raw_order["customer_id"],
            "delivery_address": raw_order["delivery_address"],
            "driver_id": None,
            "status": "Pending",
            "created_at": now,
            "updated_at": now,
        })
        return Delivery(**saved)

    def assign_driver(self, delivery_id: int, driver_id: int, user) -> Delivery:
        current = self.repository.get_by_id(delivery_id)
        if current is None:
            raise LookupError(f"Delivery {delivery_id} not found")

        self._check_dispatch_access(user, current["restaurant_id"])

        if current["status"] == "Delivered":
            raise ValueError("Cannot reassign a delivered order")

        driver = self.user_service.require_active(driver_id)
        if driver.role != "driver":
            raise ValueError(f"User {driver_id} does not have the driver role")

        next_status = "Assigned" if current["status"] == "Pending" else current["status"]
        updated = self.repository.update(delivery_id, {
            "driver_id": driver_id,
            "status": next_status,
            "updated_at": _now_iso(),
        })
        return Delivery(**updated)

    def update_status(self, delivery_id: int, new_status: str, user) -> Delivery:
        current = self.repository.get_by_id(delivery_id)
        if current is None:
            raise LookupError(f"Delivery {delivery_id} not found")

        if user is None or not user.is_active:
            raise PermissionError("Active account required")

        is_assigned_driver = user.role == "driver" and current.get("driver_id") == user.id
        is_admin = user.role == "admin"
        if not (is_assigned_driver or is_admin):
            raise PermissionError("Only the assigned driver or an admin can update delivery status")

        if new_status not in DELIVERY_TRANSITIONS.get(current["status"], set()):
            raise ValueError(f"Cannot transition delivery from {current['status']} to {new_status}")

        if new_status == "Out for Delivery" and current.get("driver_id") is None:
            raise ValueError("A driver must be assigned before setting status to Out for Delivery")

        updated = self.repository.update(delivery_id, {
            "status": new_status,
            "updated_at": _now_iso(),
        })

        if new_status == "Delivered":
            self._set_order_status(current["order_id"], "Delivered")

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
                for r in (self.restaurant_service.list_restaurants() if self.restaurant_service else [])
                if r.owner_id == user.id
            }
            return [Delivery(**row) for row in rows if row["restaurant_id"] in owned_ids]

        raise PermissionError("Not allowed to list deliveries")