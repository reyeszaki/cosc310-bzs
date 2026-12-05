from pydantic import BaseModel, Field
from typing import Literal


class OrderItem(BaseModel):
    menu_item_id: int
    name: str
    unit_price: float
    quantity: int = Field(strict=True, gt=0)
    line_total: float


class Order(BaseModel):
    id: int
    customer_id: int
    restaurant_id: int
    restaurant_name: str | None = None
    delivery_address: str
    items: list[OrderItem]
    total: float
    status: str
    created_at: str

class UpdateOrderStatus(BaseModel):
    status: Literal["Preparing", "Ready"]