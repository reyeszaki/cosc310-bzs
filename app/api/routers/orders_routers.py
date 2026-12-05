from fastapi import APIRouter, Depends, HTTPException, Path

from app.api.dependencies import get_order_service, require_role, user_service
from app.api.routers.cart_routers import get_cart_service
from app.schema.orders_schema import Order, UpdateOrderStatus
from app.schema.users_schema import UserPublic
from app.services.checkout_service import CheckoutService
from app.services.orders_service import OrderService

router = APIRouter(tags=["orders"], responses={
    401: {"description": "Missing or invalid token, or inactive account"},
    403: {"description": "Not allowed for this role"},
})


def get_checkout_service(
    carts=Depends(get_cart_service),
    orders: OrderService = Depends(get_order_service),
) -> CheckoutService:
    return CheckoutService(
        user_service, carts, carts.menu_service,
        carts.restaurant_repo, orders,
    )


@router.post(
    "/checkout", response_model=Order, status_code=201,
    summary="Checkout your cart",
    description="Validate and save the cart as an order, or finish clearing a cart for its saved order.",
)
def checkout(
    user: UserPublic = Depends(require_role("customer")),
    service=Depends(get_checkout_service),
    checkout_id: str | None = None,
) -> Order:
    try:
        return service.checkout(user.id, checkout_id)
    except LookupError as error:
        raise HTTPException(status_code=404, detail=str(error))
    except ValueError as error:
        raise HTTPException(status_code=409, detail=str(error))
    except OSError as error:
        # Application permission errors have no filesystem error number.
        if isinstance(error, PermissionError) and error.errno is None:
            raise HTTPException(status_code=403, detail=str(error)) from error
        raise HTTPException(
            status_code=500,
            detail="Could not finish checkout. Check your orders or retry checkout.",
        ) from error


@router.get("/orders", response_model=list[Order], summary="View your orders")
def get_orders(
    user: UserPublic = Depends(require_role("customer")),
    service: OrderService = Depends(get_order_service),
) -> list[Order]:
    return service.get_orders(user.id)


@router.get("/orders/{order_id}", response_model=Order, summary="View one of your orders")
def get_order(
    order_id: int = Path(gt=0),
    user: UserPublic = Depends(require_role("customer")),
    service: OrderService = Depends(get_order_service),
) -> Order:
    try:
        return service.get_order(user.id, order_id)
    except LookupError as error:
        raise HTTPException(status_code=404, detail=str(error))

@router.patch("/orders/{order_id}/status", response_model=Order)
def update_order_status(
    request: UpdateOrderStatus,
    order_id: int = Path(gt=0),
    admin: UserPublic = Depends(require_role("admin")),
    service: OrderService = Depends(get_order_service),
) -> Order:
    try:
        return service.transition_order(order_id, request.status)
    except LookupError as error:
        raise HTTPException(status_code=404, detail=str(error)) from error
    except ValueError as error:
        raise HTTPException(status_code=409, detail=str(error)) from error


@router.post("/orders/{order_id}/cancel", response_model=Order)
def cancel_order(
    order_id: int = Path(gt=0),
    user: UserPublic = Depends(require_role("customer")),
    service: OrderService = Depends(get_order_service),
) -> Order:
    try:
        return service.cancel_order(user.id, order_id)
    except LookupError as error:
        raise HTTPException(status_code=404, detail=str(error)) from error
    except ValueError as error:
        raise HTTPException(status_code=409, detail=str(error)) from error
