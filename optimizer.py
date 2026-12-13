import random
import math
import time
import main


def simulated_annealing(orders, machines, workers, tps_dict, ops_dict, orders_dict,
                        iterations=1000, time_limit=30, T0=1000, cooling=0.995, seed=None):
    if seed is not None:
        random.seed(seed)

    current = list(orders)
    current_sched = main.build_schedule(current, machines, workers, tps_dict, ops_dict)
    current_cost = main.evaluate_schedule(current_sched, orders_dict)[0]
    best, best_cost, best_sched = list(current), current_cost, current_sched

    if len(current) < 2:
        return best_sched, best_cost

    T = T0
    start = time.time()

    for _ in range(iterations):
        if time.time() - start > time_limit:
            break

        cand = current[:]
        i, j = random.sample(range(len(cand)), 2)
        cand[i], cand[j] = cand[j], cand[i]

        sched = main.build_schedule(cand, machines, workers, tps_dict, ops_dict)
        cost = main.evaluate_schedule(sched, orders_dict)[0]

        delta = cost - current_cost
        if delta < 0 or random.random() < math.exp(-delta / max(T, 1e-9)):
            current, current_cost = cand, cost
            if cost < best_cost:
                best, best_cost, best_sched = cand, cost, sched
        T *= cooling

    return best_sched, best_cost