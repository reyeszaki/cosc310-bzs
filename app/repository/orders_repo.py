import json
from pathlib import Path
from threading import RLock

DEFAULT_DATA_PATH = Path(__file__).resolve().parents[2] / "data" / "orders.json"


class OrderRepository:
    def __init__(self, data_path=DEFAULT_DATA_PATH):
        self.data_path = Path(data_path)
        self._lock = RLock()

    def get_all(self) -> list[dict]:
        with self._lock:
            if not self.data_path.exists():
                return []
            with self.data_path.open(encoding="utf-8") as source:
                return json.load(source)

    def get_by_id(self, order_id: int) -> dict | None:
        for order in self.get_all():
            if order["id"] == order_id:
                return order
        return None

    def get_by_checkout(self, customer_id: int, checkout_id: str) -> dict | None:
        # The old shared ID cannot identify which cart created an order.
        if checkout_id == "legacy":
            return None
        for order in self.get_all():
            if order["customer_id"] == customer_id and order.get("checkout_id") == checkout_id:
                return order
        return None
    
    def update_status(
        self, order_id: int, expected_status: str, new_status: str
    ) -> dict:
        with self._lock:
            orders = self.get_all()
            for order in orders:
                if order["id"] == order_id:
                    if order["status"] != expected_status:
                        raise ValueError("Order status changed. Refresh and try again.")
                    order["status"] = new_status
                    self._save_all(orders)
                    return order

            raise LookupError("Order not found")

    def _save_all(self, orders: list[dict]) -> None:
        self.data_path.parent.mkdir(parents=True, exist_ok=True)
        temporary_path = self.data_path.with_suffix(".tmp")
        with temporary_path.open("w", encoding="utf-8") as target:
            json.dump(orders, target, indent=2, allow_nan=False)
        temporary_path.replace(self.data_path)

    def create(self, fields: dict) -> dict:
        with self._lock:
            orders = self.get_all()
            new_id = 1
            for order in orders:
                if order["id"] >= new_id:
                    new_id = order["id"] + 1
            saved_order = fields.copy()
            saved_order["id"] = new_id
            orders.append(saved_order)
            #self.data_path.parent.mkdir(parents=True, exist_ok=True)
            #temporary_path = self.data_path.with_suffix(".tmp")
            #with temporary_path.open("w", encoding="utf-8") as target:
             #   json.dump(orders, target, indent=2, allow_nan=False)
            #temporary_path.replace(self.data_path)
            self._save_all(orders)
            return saved_order
