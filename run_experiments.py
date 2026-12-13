"""
Итоговый эксперимент для отчёта (Задание №5, часть 2).
Сравниваем три подхода на трёх наборах данных:
  1) Жадный алгоритм (порядок FIFO = по id);
  2) Лучшее правило приоритета;
  3) Имитация отжига (5 seed'ов).
"""

import os
import time
import database
import main
import optimizer

DATASETS = ["data_small", "data_medium", "data_large"]
RULES = ["FIFO", "EDD", "SPT", "LPT", "WSPT"]
SA_ITERATIONS = 500
SA_TIME_LIMIT = 10
SA_SEEDS = [0, 1, 2, 3, 4]


def reset_db():
    db_path = os.path.join(os.path.dirname(os.path.abspath(database.__file__)), database.DB_FILE)
    if os.path.exists(db_path):
        os.remove(db_path)


def load_all():
    res = database.get_resources()
    machines = [main.Resource(r[0], r[1], r[2]) for r in res if r[2] is True]
    workers = [main.Resource(r[0], r[1], r[2]) for r in res if r[2] is False]

    orders = [main.Order(id=o["id"], order_date=o["order_date"], date_start=o["date_start"],
                        deadline=o["deadline"], fine=o["fine"], tp_id=o["tp_id"], weight=o["weight"])
              for o in database.get_orders()]
    orders_dict = {o.id: o for o in orders}
    ops_dict = {r[0]: main.Operation(r[0], r[1], r[2]) for r in database.get_all_operations()}
    tps_dict = {tp_id: database.get_operations_for_tp(tp_id)
                for tp_id in set(o.tp_id for o in orders)}
    return machines, workers, orders, orders_dict, ops_dict, tps_dict


def evaluate(sorted_orders, machines, workers, tps_dict, ops_dict, orders_dict):
    t0 = time.time()
    sched = main.build_schedule(sorted_orders, machines, workers, tps_dict, ops_dict)
    elapsed = time.time() - t0
    fine, late, _, _ = main.evaluate_schedule(sched, orders_dict)
    return fine, late, elapsed, sched


def fmt(x, w=12):
    return f"{x:<{w}}"


def main_run():
    print(f"{'Подход':<26}| {'Набор':<12}| {'Штраф':<14}| {'Просрочек':<10}| {'Время, с':<10}")
    print("-" * 90)

    for ds in DATASETS:
        reset_db()
        database.init_from_csv(csv_dir=ds)
        machines, workers, orders, orders_dict, ops_dict, tps_dict = load_all()

        # 1) Жадный (FIFO)
        greedy_sorted = sorted(orders, key=lambda o: o.id)
        g_fine, g_late, g_time, _ = evaluate(greedy_sorted, machines, workers, tps_dict, ops_dict, orders_dict)
        print(f"{'Жадный (FIFO)':<26}| {ds:<12}| {fmt(f'{g_fine:.2f}', 14)}| {g_late:<10}| {g_time:<10.4f}")

        # 2) Лучшее правило
        best_rule, best_fine, best_late, best_time, best_sorted = None, None, None, None, None
        for rule in RULES:
            so = main.sort_orders(orders, rule, tps_dict, ops_dict)
            f, l, t, _ = evaluate(so, machines, workers, tps_dict, ops_dict, orders_dict)
            if best_fine is None or f < best_fine:
                best_rule, best_fine, best_late, best_time, best_sorted = rule, f, l, t, so
        print(f"{'Правило ' + best_rule:<26}| {ds:<12}| {fmt(f'{best_fine:.2f}', 14)}| {best_late:<10}| {best_time:<10.4f}")

        # 3) SA, 5 seed'ов
        sa_runs = []
        for seed in SA_SEEDS:
            t0 = time.time()
            sa_sched, sa_fine = optimizer.simulated_annealing(
                best_sorted, machines, workers, tps_dict, ops_dict, orders_dict,
                iterations=SA_ITERATIONS, time_limit=SA_TIME_LIMIT, seed=seed,
            )
            sa_time = time.time() - t0
            _, sa_late, _, _ = main.evaluate_schedule(sa_sched, orders_dict)
            sa_runs.append({"seed": seed, "fine": sa_fine, "late": sa_late, "time": sa_time})
            print(f"{'  SA seed ' + str(seed):<26}| {ds:<12}| {fmt(f'{sa_fine:.2f}', 14)}| {sa_late:<10}| {sa_time:<10.4f}")

        fines = [r["fine"] for r in sa_runs]
        best_idx = fines.index(min(fines))
        avg = sum(fines) / len(fines)
        print(f"{'  SA best/avg/worst':<26}| {ds:<12}| {fmt(f'{min(fines):.2f}', 8)} "
              f"{fmt(f'{avg:.2f}', 6)} {fmt(f'{max(fines):.2f}', 6)}| "
              f"late={sa_runs[best_idx]['late']:<6}| "
              f"{(sum(r['time'] for r in sa_runs)/len(sa_runs)):<10.4f}")
        print("-" * 90)


if __name__ == "__main__":
    main_run()