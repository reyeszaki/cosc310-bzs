from fastapi import APIRouter, Depends, HTTPException, Path, status

from app.api.dependencies import (
    get_order_service,
    get_restaurant_service,
    require_role,
    user_service,
)
from app.repository.delivery_repo import DeliveryRepository
from app.schema.delivery_schema import (
    AssignDriverRequest,
    CreateDeliveryRequest,
    Delivery,
    UpdateDeliveryStatusRequest,
)
from app.schema.users_schema import UserPublic
from app.services.delivery_service import DeliveryService
from app.services.orders_service import OrderService

router = APIRouter(prefix="/deliveries", tags=["deliveries"])

delivery_repo = DeliveryRepository()
delivery_service = DeliveryService(
    delivery_repo,
    get_order_service(),
    user_service,
    get_restaurant_service(),
)


def get_delivery_service(
    orders: OrderService = Depends(get_order_service),
) -> DeliveryService:
    if delivery_service.orders_service is orders:
        return delivery_service
    return DeliveryService(
        delivery_service.repository,
        orders,
        delivery_service.user_service,
        delivery_service.restaurant_service,
    )


@router.get("", response_model=list[Delivery])
def list_deliveries(
    user: UserPublic = Depends(require_role("admin", "owner", "driver", "customer")),
    service: DeliveryService = Depends(get_delivery_service),
) -> list[Delivery]:
    try:
        return service.list_deliveries(user)
    except PermissionError as exc:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=str(exc)) from exc


@router.get("/{delivery_id}", response_model=Delivery)
def get_delivery(
    delivery_id: int = Path(gt=0),
    user: UserPublic = Depends(require_role("admin", "owner", "driver", "customer")),
    service: DeliveryService = Depends(get_delivery_service),
) -> Delivery:
    try:
        return service.get_delivery(delivery_id, user)
    except LookupError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
    except PermissionError as exc:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=str(exc)) from exc


@router.post("", response_model=Delivery, status_code=status.HTTP_201_CREATED)
def create_delivery(
    request: CreateDeliveryRequest,
    user: UserPublic = Depends(require_role("owner", "admin")),
    service: DeliveryService = Depends(get_delivery_service),
) -> Delivery:
    try:
        return service.create_delivery(request.order_id, user)
    except LookupError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
    except PermissionError as exc:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(exc)) from exc


@router.patch("/{delivery_id}/assign", response_model=Delivery)
def assign_driver(
    request: AssignDriverRequest,
    delivery_id: int = Path(gt=0),
    user: UserPublic = Depends(require_role("owner", "admin")),
    service: DeliveryService = Depends(get_delivery_service),
) -> Delivery:
    try:
        return service.assign_driver(delivery_id, request.driver_id, user)
    except LookupError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
    except PermissionError as exc:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(exc)) from exc


@router.patch("/{delivery_id}/status", response_model=Delivery)
def update_delivery_status(
    request: UpdateDeliveryStatusRequest,
    delivery_id: int = Path(gt=0),
    user: UserPublic = Depends(require_role("driver", "admin")),
    service: DeliveryService = Depends(get_delivery_service),
) -> Delivery:
    try:
        return service.update_status(delivery_id, request.status, user)
    except LookupError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
    except PermissionError as exc:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(exc)) from exc