import io
import csv
import datetime
from flask import Flask, request, jsonify, Response, render_template

import database
import main
import optimizer

app = Flask(__name__)


# ---------- ХЕЛПЕРЫ ----------

def load_all_data():
    res_rows = database.get_resources()
    machines = [main.Resource(r[0], r[1], r[2]) for r in res_rows if r[2]]
    workers = [main.Resource(r[0], r[1], r[2]) for r in res_rows if not r[2]]
    resources_dict = {r[0]: r[1] for r in res_rows}

    orders = []
    for o in database.get_orders():
        orders.append(main.Order(
            id=o["id"], order_date=o["order_date"], date_start=o["date_start"],
            deadline=o["deadline"], fine=o["fine"], tp_id=o["tp_id"], weight=o["weight"],
        ))
    orders_dict = {o.id: o for o in orders}

    ops_dict = {r[0]: main.Operation(r[0], r[1], r[2]) for r in database.get_all_operations()}

    tps_dict = {}
    for tp_id in set(o.tp_id for o in orders):
        tps_dict[tp_id] = database.get_operations_for_tp(tp_id)

    return machines, workers, resources_dict, orders, orders_dict, ops_dict, tps_dict


def schedule_to_json(schedule_items):
    return [{
        "order_id": it.order_id,
        "operation_id": it.operation_id,
        "worker_id": it.worker_id,
        "machine_id": it.machine_id,
        "start_time": it.start_time.isoformat() if it.start_time else None,
        "end_time": it.end_time.isoformat() if it.end_time else None,
    } for it in schedule_items]


# ---------- ГЛАВНАЯ СТРАНИЦА ----------

@app.get("/")
def index():
    return render_template("index.html")


# ---------- РЕСУРСЫ ----------

@app.get("/api/resources")
def api_get_resources():
    return jsonify([{"id": r[0], "name": r[1], "is_machine": bool(r[2])}
                    for r in database.get_resources()])


@app.post("/api/resources")
def api_add_resource():
    data = request.get_json(silent=True) or {}
    name = data.get("name")
    is_machine = data.get("is_machine")
    if not name or not isinstance(name, str):
        return jsonify({"error": "Поле 'name' обязательно"}), 400
    if is_machine is None:
        return jsonify({"error": "Поле 'is_machine' обязательно"}), 400
    new_id = database.add_resource(name, bool(is_machine))
    return jsonify({"id": new_id, "name": name, "is_machine": bool(is_machine)}), 201


@app.delete("/api/resources/<int:resource_id>")
def api_delete_resource(resource_id):
    n = database.delete_resource(resource_id)
    if n == 0:
        return jsonify({"error": f"Ресурс {resource_id} не найден"}), 404
    return jsonify({"status": "deleted", "id": resource_id}), 200


# ---------- ТЕХПРОЦЕССЫ ----------

@app.get("/api/products")
def api_get_products():
    return jsonify([{"id": r[0], "name": r[1]} for r in database.get_products()])


@app.post("/api/products")
def api_add_product():
    data = request.get_json(silent=True) or {}
    name = data.get("name")
    operations = data.get("operations")
    if not name or not isinstance(name, str):
        return jsonify({"error": "Поле 'name' обязательно"}), 400
    if not operations or not isinstance(operations, list):
        return jsonify({"error": "Поле 'operations' обязательно (непустой список)"}), 400
    for op in operations:
        if "name" not in op or "duration" not in op:
            return jsonify({"error": "Каждая операция должна иметь 'name' и 'duration'"}), 400
        if int(op["duration"]) <= 0:
            return jsonify({"error": "duration должен быть > 0"}), 400
    tp_id = database.add_product(name, operations)
    return jsonify({"id": tp_id, "name": name, "operations": operations}), 201


@app.delete("/api/products/<int:tp_id>")
def api_delete_product(tp_id):
    n = database.delete_product(tp_id)
    if n == 0:
        return jsonify({"error": f"Техпроцесс {tp_id} не найден"}), 404
    return jsonify({"status": "deleted", "id": tp_id}), 200


@app.get("/api/products/<int:tp_id>/operations")
def api_get_product_operations(tp_id):
    op_ids = database.get_operations_for_tp(tp_id)
    if not op_ids:
        return jsonify({"error": f"Техпроцесс {tp_id} не найден или пуст"}), 404
    ops = {r[0]: {"id": r[0], "name": r[1], "duration": r[2]}
           for r in database.get_all_operations()}
    return jsonify([ops[op_id] for op_id in op_ids if op_id in ops])


# ---------- ЗАКАЗЫ ----------

@app.get("/api/orders")
def api_get_orders():
    orders = database.get_orders()
    for o in orders:
        o["order_date"] = o["order_date"].isoformat()
        o["date_start"] = o["date_start"].isoformat()
        o["deadline"] = o["deadline"].isoformat()
    return jsonify(orders)


@app.post("/api/orders")
def api_add_order():
    data = request.get_json(silent=True) or {}
    for field in ("date_start", "deadline", "fine", "tp_id", "weight"):
        if field not in data:
            return jsonify({"error": f"Поле '{field}' обязательно"}), 400
    try:
        ds = datetime.datetime.fromisoformat(data["date_start"])
        dl = datetime.datetime.fromisoformat(data["deadline"])
    except ValueError:
        return jsonify({"error": "Даты должны быть ISO (YYYY-MM-DDTHH:MM:SS)"}), 400
    if dl <= ds:
        return jsonify({"error": "deadline должен быть позже date_start"}), 400

    if not any(p[0] == int(data["tp_id"]) for p in database.get_products()):
        return jsonify({"error": f"Техпроцесс {data['tp_id']} не существует"}), 400

    order_date = datetime.datetime.now()
    if data.get("order_date"):
        try:
            order_date = datetime.datetime.fromisoformat(data["order_date"])
        except ValueError:
            pass

    new_id = database.add_order(order_date, ds, dl, int(data["fine"]), int(data["tp_id"]), int(data["weight"]))
    return jsonify({"id": new_id, "status": "created"}), 201


@app.delete("/api/orders/<int:order_id>")
def api_delete_order(order_id):
    n = database.delete_order(order_id)
    if n == 0:
        return jsonify({"error": f"Заказ {order_id} не найден"}), 404
    return jsonify({"status": "deleted", "id": order_id}), 200


@app.post("/api/orders/import")
def api_import_orders():
    if "file" not in request.files:
        return jsonify({"error": "Файл не передан (поле 'file')"}), 400
    file = request.files["file"]
    try:
        text = file.read().decode("utf-8-sig")
    except UnicodeDecodeError:
        return jsonify({"error": "Файл должен быть UTF-8"}), 400
    rows = list(csv.DictReader(io.StringIO(text)))
    loaded, rejected = database.import_orders_csv_rows(rows)
    return jsonify({"loaded": loaded, "rejected_count": len(rejected), "rejected": rejected})


# ---------- ПЛАНИРОВАНИЕ ----------

@app.post("/api/schedule/run")
def api_run_schedule():
    data = request.get_json(silent=True) or {}
    rule = data.get("rule", "EDD")
    use_algorithm = bool(data.get("use_algorithm", False))
    iterations = int(data.get("iterations", 1000))
    time_limit = float(data.get("time_limit", 30))

    machines, workers, resources_dict, orders, orders_dict, ops_dict, tps_dict = load_all_data()
    if not orders:
        return jsonify({"error": "Нет заказов для планирования"}), 400

    sorted_orders = main.sort_orders(orders, rule, tps_dict, ops_dict)
    t0 = datetime.datetime.now()
    schedule = main.build_schedule(sorted_orders, machines, workers, tps_dict, ops_dict)

    if use_algorithm:
        schedule, _ = optimizer.simulated_annealing(
            sorted_orders, machines, workers, tps_dict, ops_dict, orders_dict,
            iterations=iterations, time_limit=time_limit,
        )
    elapsed = (datetime.datetime.now() - t0).total_seconds()

    db_items = [{
        "order_id": it.order_id,
        "operation_id": it.operation_id,
        "worker_id": it.worker_id,
        "machine_id": it.machine_id,
        "start_time": it.start_time,
        "end_time": it.end_time,
    } for it in schedule]
    database.save_schedule(db_items)

    fine, late_count, max_tard, end_time = main.evaluate_schedule(schedule, orders_dict)

    return jsonify({
        "rule": rule,
        "used_algorithm": use_algorithm,
        "items": schedule_to_json(schedule),
        "metrics": {
            "weighted_fine": round(fine, 2),
            "late_orders": late_count,
            "max_tardiness_hours": round(max_tard, 2),
            "last_end": end_time.isoformat() if end_time != datetime.datetime.min else None,
            "calc_time_sec": round(elapsed, 4),
        },
    })


@app.get("/api/schedule")
def api_get_schedule():
    sort_by = request.args.get("sort", "order_id")
    order = request.args.get("order", "asc")
    rows = database.get_last_schedule(sort_by, order)
    if not rows:
        return jsonify({"error": "Расписание ещё не рассчитывалось"}), 404
    return jsonify(rows)


@app.get("/api/schedule/timeline")
def api_timeline():
    data = database.get_schedule_for_timeline()
    if not data["items"]:
        return jsonify({"error": "Расписание ещё не рассчитывалось"}), 404
    return jsonify(data)


@app.get("/api/schedule/stats")
def api_stats():
    items = database.get_last_schedule()
    if not items:
        return jsonify({"error": "Расписание ещё не рассчитывалось"}), 404

    orders = {o["id"]: o for o in database.get_orders()}
    order_end = {}
    for it in items:
        end = datetime.datetime.fromisoformat(it["end_time"])
        order_end[it["order_id"]] = max(order_end.get(it["order_id"], end), end)

    total_fine = 0.0
    late_count = 0
    max_tard = 0.0
    for oid, end in order_end.items():
        o = orders.get(oid)
        if not o:
            continue
        if end > o["deadline"]:
            tard = (end - o["deadline"]).total_seconds() / 3600.0
            total_fine += tard * o["fine"] * o["weight"]
            late_count += 1
            max_tard = max(max_tard, tard)

    starts = [datetime.datetime.fromisoformat(it["start_time"]) for it in items]
    ends = [datetime.datetime.fromisoformat(it["end_time"]) for it in items]
    span = (max(ends) - min(starts)).total_seconds() or 1

    load = []
    for r in database.get_resources():
        rid = r[0]
        busy = 0.0
        for it in items:
            if it["worker_id"] == rid or it["machine_id"] == rid:
                s = datetime.datetime.fromisoformat(it["start_time"])
                e = datetime.datetime.fromisoformat(it["end_time"])
                busy += (e - s).total_seconds()
        load.append({
            "id": rid, "name": r[1], "is_machine": bool(r[2]),
            "load_percent": round(busy / span * 100, 2),
        })

    return jsonify({
        "total_weighted_fine": round(total_fine, 2),
        "late_orders": late_count,
        "max_tardiness_hours": round(max_tard, 2),
        "last_end": max(order_end.values()).isoformat() if order_end else None,
        "load": load,
    })


@app.get("/api/schedule/export")
def api_export_schedule():
    rows = database.get_last_schedule()
    if not rows:
        return jsonify({"error": "Расписание ещё не рассчитывалось"}), 404

    output = io.StringIO()
    writer = csv.writer(output, delimiter=";")
    writer.writerow(["order_id", "operation_id", "worker_id", "machine_id", "start_time", "end_time"])
    for r in rows:
        writer.writerow([r["order_id"], r["operation_id"], r["worker_id"],
                         r["machine_id"], r["start_time"], r["end_time"]])

    return Response(
        output.getvalue(),
        mimetype="text/csv",
        headers={"Content-Disposition": "attachment; filename=schedule.csv"},
    )


if __name__ == "__main__":
    database.init_from_csv()
    app.run(host="127.0.0.1", port=5000, debug=True)