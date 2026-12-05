from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


DeliveryStatus = Literal["Pending", "Assigned", "Out for Delivery", "Delivered"]


class CreateDeliveryRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    order_id: int = Field(gt=0)


class AssignDriverRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    driver_id: int = Field(gt=0)


class UpdateDeliveryStatusRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    status: Literal["Out for Delivery", "Delivered"]


class Delivery(BaseModel):
    id: int
    order_id: int
    restaurant_id: int
    customer_id: int
    delivery_address: str
    driver_id: int | None = None
    status: DeliveryStatus = "Pending"
    created_at: str
    updated_at: str