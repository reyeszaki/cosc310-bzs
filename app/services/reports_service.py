from app.repository.orders_repo import OrderRepository
from app.schema.reports_schema import MostOrderedItem, OrderStatusCount, RestaurantRevenue


class ReportService:
    def __init__(self, repository: OrderRepository) -> None:
        self.repository = repository

    def get_order_counts(self) -> list[OrderStatusCount]:
        counts = {}
        for order in self.repository.get_all():
            status = order['status']
            counts[status] = counts.get(status, 0) + 1

        results = []
        for status in sorted(counts):
            results.append(OrderStatusCount(status=status, count=counts[status]))
        return results

    def get_restaurant_revenue(self) -> list[RestaurantRevenue]:
        totals = {}
        for order in self.repository.get_all():
            if order['status'] != 'Delivered':
                continue
            restaurant_id = order['restaurant_id']
            if restaurant_id not in totals:
                totals[restaurant_id] = {'name': None, 'cents': 0}
            if not totals[restaurant_id]['name']:
                totals[restaurant_id]['name'] = order.get('restaurant_name')
            totals[restaurant_id]['cents'] += round(order['total'] * 100)

        results = []
        for restaurant_id in sorted(totals):
            results.append(RestaurantRevenue(
                restaurant_id=restaurant_id,
                restaurant_name=totals[restaurant_id]['name'],
                revenue=totals[restaurant_id]['cents'] / 100,
            ))
        return results

    def get_most_ordered_items(self) -> list[MostOrderedItem]:
        totals = {}
        for order in self.repository.get_all():
            if order['status'] != 'Delivered':
                continue
            for item in order['items']:
                key = (order['restaurant_id'], item['menu_item_id'])
                if key not in totals:
                    totals[key] = {'name': item['name'], 'quantity': 0}
                totals[key]['quantity'] += item['quantity']

        results = []
        for key, item in totals.items():
            results.append(MostOrderedItem(
                restaurant_id=key[0],
                menu_item_id=key[1],
                name=item['name'],
                total_quantity=item['quantity'],
            ))
        results.sort(key=lambda row: (-row.total_quantity, row.restaurant_id, row.menu_item_id))
        return results
