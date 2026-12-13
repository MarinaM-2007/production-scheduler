import csv
import datetime
from dataclasses import dataclass
from typing import List, Optional


@dataclass
class Order:
    id: int
    order_date: datetime.datetime
    date_start: datetime.datetime
    deadline: datetime.datetime
    fine: int
    tp_id: int
    weight: int


@dataclass
class Operation:
    id: int
    name: str
    duration: int


@dataclass
class Resource:
    id: int
    name: str
    is_machine: bool


@dataclass
class ScheduleItem:
    order_id: int
    operation_id: int
    worker_id: Optional[int]
    machine_id: Optional[int]
    start_time: datetime.datetime
    end_time: datetime.datetime


def get_order_duration(order, tps_dict, ops_dict):
    op_ids = tps_dict.get(order.tp_id, [])
    total = 0
    for op_id in op_ids:
        if op_id in ops_dict:
            total += ops_dict[op_id].duration
    return total


def sort_orders(orders, rule, tps_dict, ops_dict=None):
    if ops_dict is None:
        ops_dict = {}
    if rule == "FIFO":
        return sorted(orders, key=lambda x: x.id)
    if rule == "EDD":
        return sorted(orders, key=lambda x: x.deadline)
    if rule == "SPT":
        return sorted(orders, key=lambda x: get_order_duration(x, tps_dict, ops_dict))
    if rule == "LPT":
        return sorted(orders, key=lambda x: get_order_duration(x, tps_dict, ops_dict), reverse=True)
    if rule == "WSPT":
        return sorted(orders, key=lambda x: x.weight / max(1, get_order_duration(x, tps_dict, ops_dict)), reverse=True)
    return list(orders)


def evaluate_schedule(schedule_items, orders_dict):
    """Штраф считается ПО ЗАКАЗУ: берём время окончания последней операции заказа."""
    order_end = {}
    for item in schedule_items:
        order_end[item.order_id] = max(order_end.get(item.order_id, item.end_time), item.end_time)

    total_weighted_fine = 0.0
    late_orders = 0
    max_tardiness = 0.0

    for order_id, end_time in order_end.items():
        order = orders_dict.get(order_id)
        if not order:
            continue
        if end_time > order.deadline:
            tardiness = (end_time - order.deadline).total_seconds() / 3600.0
            total_weighted_fine += tardiness * order.fine * order.weight
            late_orders += 1
            max_tardiness = max(max_tardiness, tardiness)

    last_end_time = max(order_end.values()) if order_end else datetime.datetime.min
    return total_weighted_fine, late_orders, max_tardiness, last_end_time


def build_schedule(sorted_orders, machines, workers, tps_dict, ops_dict):
    result = []
    machine_busy = {m.id: [] for m in machines}
    worker_busy = {w.id: [] for w in workers}

    def is_free(busy_intervals, start, end):
        for s, e in busy_intervals:
            if start < e and end > s:
                return False
        return True

    for order in sorted_orders:
        op_ids = tps_dict.get(order.tp_id, [])
        current_time = order.date_start

        for op_id in op_ids:
            op = ops_dict.get(op_id)
            if not op:
                continue

            placed = False
            attempts = 0
            while not placed:
                attempts += 1
                if attempts > 2000:
                    break
                end_time = current_time + datetime.timedelta(hours=op.duration)

                free_machine = next((m for m in machines if is_free(machine_busy[m.id], current_time, end_time)), None)
                free_worker = next((w for w in workers if is_free(worker_busy[w.id], current_time, end_time)), None)

                if free_machine and free_worker:
                    result.append(ScheduleItem(
                        order_id=order.id,
                        operation_id=op.id,
                        worker_id=free_worker.id,
                        machine_id=free_machine.id,
                        start_time=current_time,
                        end_time=end_time,
                    ))
                    machine_busy[free_machine.id].append((current_time, end_time))
                    worker_busy[free_worker.id].append((current_time, end_time))
                    current_time = end_time
                    placed = True
                else:
                    current_time += datetime.timedelta(hours=1)
    return result


def export_to_csv(schedule_items, orders_dict, ops_dict, resources_dict, file_path="schedule.csv"):
    sorted_items = sorted(schedule_items, key=lambda x: (x.order_id, x.start_time))
    with open(file_path, "w", newline="", encoding="utf-8-sig") as f:
        writer = csv.writer(f, delimiter=";")
        writer.writerow(["Заказ", "Операция", "Сотрудник", "Станок", "Начало", "Окончание", "Просрочено"])
        for item in sorted_items:
            order = orders_dict.get(item.order_id)
            op_name = ops_dict[item.operation_id].name if item.operation_id in ops_dict else "?"
            worker_name = resources_dict.get(item.worker_id, "Нет")
            machine_name = resources_dict.get(item.machine_id, "Нет")
            is_late = "Да" if order and item.end_time > order.deadline else "Нет"
            writer.writerow([
                f"#{item.order_id}", op_name, worker_name, machine_name,
                item.start_time.strftime("%Y-%m-%d %H:%M"),
                item.end_time.strftime("%Y-%m-%d %H:%M"), is_late,
            ])