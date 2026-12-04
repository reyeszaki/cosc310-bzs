from concurrent.futures import ThreadPoolExecutor
from threading import Barrier, Event

from app.repository.orders_repo import OrderRepository


def test_order_reads_wait_for_the_repository_lock(tmp_path):
    repository = OrderRepository(tmp_path / 'orders.json')
    started = Event()
    finished = Event()

    def read():
        started.set()
        result = repository.get_all()
        finished.set()
        return result

    with ThreadPoolExecutor(max_workers=1) as workers:
        with repository._lock:
            pending = workers.submit(read)
            assert started.wait(timeout=2)
            assert not finished.wait(timeout=0.1)
        assert pending.result(timeout=2) == []


def test_concurrent_order_reads_and_writes_keep_complete_records(tmp_path):
    repository = OrderRepository(tmp_path / 'orders.json')
    start = Barrier(4, timeout=5)

    def write(worker):
        start.wait()
        for number in range(20):
            repository.create({'customer_id': 1, 'checkout_id': str(worker) + '-' + str(number)})

    def read():
        start.wait()
        for _ in range(40):
            rows = repository.get_all()
            assert len({row['id'] for row in rows}) == len(rows)
            order = repository.get_by_checkout(1, '0-0')
            if order is not None:
                assert order['checkout_id'] == '0-0'

    with ThreadPoolExecutor(max_workers=4) as workers:
        pending = [workers.submit(write, 0), workers.submit(write, 1),
                   workers.submit(read), workers.submit(read)]
        for task in pending:
            task.result(timeout=5)
    assert len(repository.get_all()) == 40
    assert {row['id'] for row in repository.get_all()} == set(range(1, 41))
