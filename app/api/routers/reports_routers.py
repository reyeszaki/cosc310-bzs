from fastapi import APIRouter, Depends

from app.api.dependencies import require_role
from app.api.routers.orders_routers import get_order_service
from app.schema.reports_schema import MostOrderedItem, OrderStatusCount, RestaurantRevenue
from app.schema.users_schema import UserPublic
from app.services.orders_service import OrderService
from app.services.reports_service import ReportService

router = APIRouter(prefix='/reports', tags=['reports'])


def get_report_service(
    orders: OrderService = Depends(get_order_service),
) -> ReportService:
    return ReportService(orders.repository)


@router.get(
    '/orders-by-status', response_model=list[OrderStatusCount],
    summary='Count orders by status (admin only)',
    description='Count persisted orders by their current status, including cancelled orders. Results are sorted by status. Statuses with no orders are omitted; empty data returns an empty list. No order data is changed.',
    responses={401: {'description': 'Sign-in required'},
               403: {'description': 'Admin access required'}},
)
def get_order_counts(
    admin: UserPublic = Depends(require_role('admin')),
    service: ReportService = Depends(get_report_service),
) -> list[OrderStatusCount]:
    return service.get_order_counts()


@router.get(
    '/revenue-by-restaurant', response_model=list[RestaurantRevenue],
    summary='View restaurant revenue (admin only)',
    description='Sum saved totals from delivered orders, grouped and sorted by restaurant ID. Cancelled and undelivered orders do not contribute. Names come from saved orders; missing names are null. Empty data returns an empty list. No order data is changed.',
    responses={401: {'description': 'Sign-in required'},
               403: {'description': 'Admin access required'}},
)
def get_restaurant_revenue(
    admin: UserPublic = Depends(require_role('admin')),
    service: ReportService = Depends(get_report_service),
) -> list[RestaurantRevenue]:
    return service.get_restaurant_revenue()


@router.get(
    '/most-ordered-items', response_model=list[MostOrderedItem],
    summary='View most-ordered menu items (admin only)',
    description='Add item quantities from delivered orders, grouped by restaurant ID and menu item ID. Return all groups by quantity descending, then restaurant ID and item ID ascending for ties. Names come from saved items. Empty data returns an empty list. No order data is changed.',
    responses={401: {'description': 'Sign-in required'},
               403: {'description': 'Admin access required'}},
)
def get_most_ordered_items(
    admin: UserPublic = Depends(require_role('admin')),
    service: ReportService = Depends(get_report_service),
) -> list[MostOrderedItem]:
    return service.get_most_ordered_items()
