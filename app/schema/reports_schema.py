from pydantic import BaseModel, Field


class OrderStatusCount(BaseModel):
    status: str
    count: int = Field(ge=0)


class RestaurantRevenue(BaseModel):
    restaurant_id: int
    restaurant_name: str | None = None
    revenue: float


class MostOrderedItem(BaseModel):
    restaurant_id: int
    menu_item_id: int
    name: str
    total_quantity: int = Field(gt=0)
