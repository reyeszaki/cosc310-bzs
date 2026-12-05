import json
from pathlib import Path
from threading import RLock

DEFAULT_DATA_PATH = Path(__file__).resolve().parents[2] / "data" / "deliveries.json"


class DeliveryRepository:
    def __init__(self, data_path: Path | str = DEFAULT_DATA_PATH) -> None:
        self.data_path = Path(data_path)
        self._lock = RLock()

    def get_all(self) -> list[dict]:
        with self._lock:
            if not self.data_path.exists():
                return []
            with self.data_path.open(encoding="utf-8") as source:
                return json.load(source)

    def get_by_id(self, delivery_id: int) -> dict | None:
        with self._lock:
            for row in self.get_all():
                if row["id"] == delivery_id:
                    return row
            return None

    def get_active_by_order_id(self, order_id: int) -> dict | None:
        with self._lock:
            for row in self.get_all():
                if row["order_id"] == order_id and row["status"] != "Delivered":
                    return row
            return None

    def get_by_order_id(self, order_id: int) -> list[dict]:
        with self._lock:
            return [row for row in self.get_all() if row["order_id"] == order_id]

    def _save_all(self, deliveries: list[dict]) -> None:
        self.data_path.parent.mkdir(parents=True, exist_ok=True)
        temp_path = self.data_path.with_suffix(".tmp")
        with temp_path.open("w", encoding="utf-8") as target:
            json.dump(deliveries, target, indent=2, allow_nan=False)
        temp_path.replace(self.data_path)

    def create(self, fields: dict) -> dict:
        with self._lock:
            deliveries = self.get_all()
            new_id = max((row["id"] for row in deliveries), default=0) + 1
            saved = {**fields, "id": new_id}
            deliveries.append(saved)
            self._save_all(deliveries)
            return saved

    def update(self, delivery_id: int, fields: dict) -> dict | None:
        with self._lock:
            deliveries = self.get_all()
            for row in deliveries:
                if row["id"] == delivery_id:
                    row.update(fields)
                    row["id"] = delivery_id
                    self._save_all(deliveries)
                    return row
            return None