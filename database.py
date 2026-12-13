import sqlite3
import csv
import os
import datetime

DB_FILE = "local_database.db"


def get_connection():
    conn = sqlite3.connect(DB_FILE, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON;")
    return conn


# ---------- ИНИЦИАЛИЗАЦИЯ ----------

def init_from_csv(csv_dir="data"):
    conn = get_connection()
    cur = conn.cursor()

    cur.execute("CREATE TABLE IF NOT EXISTS resource (id INTEGER PRIMARY KEY, name TEXT, is_machine BOOLEAN);")
    cur.execute("CREATE TABLE IF NOT EXISTS technical_process (id INTEGER PRIMARY KEY, name TEXT);")
    cur.execute("CREATE TABLE IF NOT EXISTS operation (id INTEGER PRIMARY KEY, name TEXT, duration INTEGER);")
    cur.execute("CREATE TABLE IF NOT EXISTS tp_operation (tp_id INTEGER, operation_id INTEGER, step_order INTEGER);")
    cur.execute("CREATE TABLE IF NOT EXISTS orders (id INTEGER PRIMARY KEY, order_date TEXT, date_start TEXT, deadline TEXT, fine INTEGER, tp_id INTEGER, weight INTEGER);")
    cur.execute("CREATE TABLE IF NOT EXISTS schedule_item (id INTEGER PRIMARY KEY AUTOINCREMENT, order_id INTEGER, operation_id INTEGER, worker_id INTEGER, machine_id INTEGER, start_time TEXT, end_time TEXT);")

    cur.execute("SELECT COUNT(*) FROM resource;")
    if cur.fetchone()[0] > 0:
        print("База уже содержит данные. Загрузка CSV пропущена.")
        cur.close(); conn.close()
        return

    print(f"Загрузка CSV из {csv_dir} ...")

    try:
        with open(os.path.join(csv_dir, "resources.csv"), "r", encoding="utf-8") as f:
            for row in csv.DictReader(f):
                try:
                    is_machine = row["is_machine"].strip().lower() in ("true", "1", "yes")
                    cur.execute("INSERT INTO resource (id, name, is_machine) VALUES (?, ?, ?)",
                                (int(row["id"]), row["name"].strip(), is_machine))
                except Exception as e:
                    print(f"[ОШИБКА] ресурс: {row} — {e}")
    except FileNotFoundError:
        print("resources.csv не найден")

    try:
        with open(os.path.join(csv_dir, "products.csv"), "r", encoding="utf-8") as f:
            for row in csv.DictReader(f):
                try:
                    cur.execute("INSERT INTO technical_process (id, name) VALUES (?, ?)",
                                (int(row["id"]), row["name"].strip()))
                except Exception as e:
                    print(f"[ОШИБКА] изделие: {row} — {e}")
    except FileNotFoundError:
        pass

    try:
        with open(os.path.join(csv_dir, "operations.csv"), "r", encoding="utf-8") as f:
            for row in csv.DictReader(f):
                try:
                    cur.execute("INSERT INTO operation (id, name, duration) VALUES (?, ?, ?)",
                                (int(row["id"]), row["name"].strip(), int(row["duration"])))
                    cur.execute("INSERT INTO tp_operation (tp_id, operation_id, step_order) VALUES (?, ?, ?)",
                                (int(row["product_id"]), int(row["id"]), int(row["step_order"])))
                except Exception as e:
                    print(f"[ОШИБКА] операция: {row} — {e}")
    except FileNotFoundError:
        pass

    try:
        with open(os.path.join(csv_dir, "orders.csv"), "r", encoding="utf-8") as f:
            for row in csv.DictReader(f):
                try:
                    cur.execute("INSERT INTO orders (id, order_date, date_start, deadline, fine, tp_id, weight) VALUES (?, ?, ?, ?, ?, ?, ?)",
                                (int(row["id"]), row["order_date"], row["date_start"], row["deadline"],
                                 int(row["fine"]), int(row["tp_id"]), int(row["weight"])))
                except Exception as e:
                    print(f"[ОШИБКА] заказ: {row} — {e}")
    except FileNotFoundError:
        pass

    conn.commit()
    cur.close(); conn.close()
    print("Загрузка завершена.")


# ---------- РЕСУРСЫ ----------

def get_resources():
    conn = get_connection()
    cur = conn.cursor()
    cur.execute("SELECT id, name, is_machine FROM resource ORDER BY id")
    rows = cur.fetchall()
    cur.close(); conn.close()
    return [(r["id"], r["name"], r["is_machine"]) for r in rows]


def add_resource(name, is_machine):
    conn = get_connection()
    cur = conn.cursor()
    cur.execute("SELECT COALESCE(MAX(id), 0) + 1 FROM resource")
    new_id = cur.fetchone()[0]
    cur.execute("INSERT INTO resource (id, name, is_machine) VALUES (?, ?, ?)",
                (new_id, name, bool(is_machine)))
    conn.commit()
    cur.close(); conn.close()
    return new_id


def delete_resource(resource_id):
    conn = get_connection()
    cur = conn.cursor()
    cur.execute("DELETE FROM resource WHERE id = ?", (resource_id,))
    n = cur.rowcount
    conn.commit()
    cur.close(); conn.close()
    return n


# ---------- ТЕХПРОЦЕССЫ (products) ----------

def get_products():
    conn = get_connection()
    cur = conn.cursor()
    cur.execute("SELECT id, name FROM technical_process ORDER BY id")
    rows = cur.fetchall()
    cur.close(); conn.close()
    return [(r["id"], r["name"]) for r in rows]


def get_operations_for_tp(tp_id):
    conn = get_connection()
    cur = conn.cursor()
    cur.execute("SELECT operation_id FROM tp_operation WHERE tp_id = ? ORDER BY step_order", (tp_id,))
    rows = cur.fetchall()
    cur.close(); conn.close()
    return [r[0] for r in rows]


def add_product(name, operations):
    """operations: list of {name: str, duration: int}"""
    conn = get_connection()
    cur = conn.cursor()
    try:
        cur.execute("SELECT COALESCE(MAX(id), 0) + 1 FROM technical_process")
        tp_id = cur.fetchone()[0]
        cur.execute("INSERT INTO technical_process (id, name) VALUES (?, ?)", (tp_id, name))

        cur.execute("SELECT COALESCE(MAX(id), 0) FROM operation")
        op_id = cur.fetchone()[0]
        for step, op in enumerate(operations, start=1):
            op_id += 1
            cur.execute("INSERT INTO operation (id, name, duration) VALUES (?, ?, ?)",
                        (op_id, op["name"], int(op["duration"])))
            cur.execute("INSERT INTO tp_operation (tp_id, operation_id, step_order) VALUES (?, ?, ?)",
                        (tp_id, op_id, step))
        conn.commit()
        return tp_id
    except Exception:
        conn.rollback()
        raise
    finally:
        cur.close(); conn.close()


def delete_product(tp_id):
    conn = get_connection()
    cur = conn.cursor()
    try:
        cur.execute("SELECT operation_id FROM tp_operation WHERE tp_id = ?", (tp_id,))
        op_ids = [r[0] for r in cur.fetchall()]
        cur.execute("DELETE FROM tp_operation WHERE tp_id = ?", (tp_id,))
        cur.execute("DELETE FROM technical_process WHERE id = ?", (tp_id,))
        n = cur.rowcount
        for op_id in op_ids:
            cur.execute("SELECT COUNT(*) FROM tp_operation WHERE operation_id = ?", (op_id,))
            if cur.fetchone()[0] == 0:
                cur.execute("DELETE FROM operation WHERE id = ?", (op_id,))
        conn.commit()
        return n
    except Exception:
        conn.rollback()
        raise
    finally:
        cur.close(); conn.close()


# ---------- ЗАКАЗЫ ----------

def get_orders():
    conn = get_connection()
    cur = conn.cursor()
    cur.execute("SELECT id, order_date, date_start, deadline, fine, tp_id, weight FROM orders ORDER BY id")
    rows = cur.fetchall()
    cur.close(); conn.close()
    return [{
        "id": r["id"],
        "order_date": datetime.datetime.fromisoformat(r["order_date"]),
        "date_start": datetime.datetime.fromisoformat(r["date_start"]),
        "deadline": datetime.datetime.fromisoformat(r["deadline"]),
        "fine": r["fine"],
        "tp_id": r["tp_id"],
        "weight": r["weight"],
    } for r in rows]


def add_order(order_date, date_start, deadline, fine, tp_id, weight):
    conn = get_connection()
    cur = conn.cursor()
    cur.execute("SELECT COALESCE(MAX(id), 0) + 1 FROM orders")
    new_id = cur.fetchone()[0]
    cur.execute("INSERT INTO orders (id, order_date, date_start, deadline, fine, tp_id, weight) VALUES (?, ?, ?, ?, ?, ?, ?)",
                (new_id, order_date.isoformat(), date_start.isoformat(), deadline.isoformat(),
                 int(fine), int(tp_id), int(weight)))
    conn.commit()
    cur.close(); conn.close()
    return new_id


def delete_order(order_id):
    conn = get_connection()
    cur = conn.cursor()
    cur.execute("DELETE FROM orders WHERE id = ?", (order_id,))
    n = cur.rowcount
    conn.commit()
    cur.close(); conn.close()
    return n


def import_orders_csv_rows(rows):
    """rows: список dict (распарсенные строки CSV).
    Возвращает (loaded, rejected), где rejected — список {row, reason}."""
    conn = get_connection()
    cur = conn.cursor()
    loaded, rejected = 0, []
    try:
        for idx, row in enumerate(rows, start=2):
            try:
                order_id = int(row["id"])
                order_date = row.get("order_date") or datetime.datetime.now().isoformat()
                date_start = row["date_start"]
                deadline = row["deadline"]
                fine = int(row["fine"])
                tp_id = int(row["tp_id"])
                weight = int(row["weight"])

                ds = datetime.datetime.fromisoformat(date_start)
                dl = datetime.datetime.fromisoformat(deadline)
                if dl <= ds:
                    raise ValueError("deadline <= date_start")

                cur.execute("SELECT 1 FROM technical_process WHERE id = ?", (tp_id,))
                if not cur.fetchone():
                    raise ValueError(f"tp_id={tp_id} не существует")

                cur.execute(
                    "INSERT INTO orders (id, order_date, date_start, deadline, fine, tp_id, weight) VALUES (?, ?, ?, ?, ?, ?, ?)",
                    (order_id, order_date, date_start, deadline, fine, tp_id, weight)
                )
                loaded += 1
            except Exception as e:
                rejected.append({"row": idx, "reason": str(e)})
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        cur.close(); conn.close()
    return loaded, rejected


# ---------- ОПЕРАЦИИ ----------

def get_all_operations():
    conn = get_connection()
    cur = conn.cursor()
    cur.execute("SELECT id, name, duration FROM operation ORDER BY id")
    rows = cur.fetchall()
    cur.close(); conn.close()
    return [(r["id"], r["name"], r["duration"]) for r in rows]


def get_operation(operation_id):
    conn = get_connection()
    cur = conn.cursor()
    cur.execute("SELECT id, name, duration FROM operation WHERE id = ?", (operation_id,))
    r = cur.fetchone()
    cur.close(); conn.close()
    return (r["id"], r["name"], r["duration"]) if r else None


# ---------- РАСПИСАНИЕ ----------

def save_schedule(schedule_items):
    conn = get_connection()
    cur = conn.cursor()
    try:
        cur.execute("DELETE FROM schedule_item")
        for item in schedule_items:
            s = item["start_time"].isoformat() if hasattr(item["start_time"], "isoformat") else item["start_time"]
            e = item["end_time"].isoformat() if hasattr(item["end_time"], "isoformat") else item["end_time"]
            cur.execute(
                "INSERT INTO schedule_item (order_id, operation_id, worker_id, machine_id, start_time, end_time) VALUES (?, ?, ?, ?, ?, ?)",
                (item["order_id"], item["operation_id"], item["worker_id"], item["machine_id"], s, e)
            )
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        cur.close(); conn.close()


def get_last_schedule(sort_by="order_id", order="asc"):
    allowed = {"id", "order_id", "operation_id", "worker_id", "machine_id", "start_time", "end_time"}
    if sort_by not in allowed:
        sort_by = "order_id"
    direction = "DESC" if order.lower() == "desc" else "ASC"

    conn = get_connection()
    cur = conn.cursor()
    cur.execute(f"SELECT id, order_id, operation_id, worker_id, machine_id, start_time, end_time FROM schedule_item ORDER BY {sort_by} {direction}")
    rows = cur.fetchall()
    cur.close(); conn.close()
    return [dict(r) for r in rows]


def get_schedule_for_timeline():
    """Возвращает {groups, items} для vis.js Timeline."""
    conn = get_connection()
    cur = conn.cursor()

    cur.execute("SELECT id, name, is_machine FROM resource ORDER BY is_machine DESC, id")
    groups = [{"id": r["id"], "content": r["name"]} for r in cur.fetchall()]

    cur.execute("SELECT id, name FROM operation")
    op_names = {r["id"]: r["name"] for r in cur.fetchall()}

    cur.execute("SELECT id, deadline FROM orders")
    deadlines = {r["id"]: r["deadline"] for r in cur.fetchall()}

    cur.execute("SELECT order_id, operation_id, worker_id, machine_id, start_time, end_time FROM schedule_item ORDER BY order_id, start_time")
    rows = cur.fetchall()
    cur.close(); conn.close()

    items = []
    for r in rows:
        op_name = op_names.get(r["operation_id"], "?")
        label = f"#{r['order_id']} {op_name}"
        title = (f"Заказ #{r['order_id']}\n"
                 f"Операция: {op_name}\n"
                 f"Сотрудник (ID): {r['worker_id']}\n"
                 f"Станок (ID): {r['machine_id']}\n"
                 f"Начало: {r['start_time']}\n"
                 f"Окончание: {r['end_time']}")

        is_late = False
        dl_str = deadlines.get(r["order_id"])
        if dl_str:
            try:
                if datetime.datetime.fromisoformat(r["end_time"]) > datetime.datetime.fromisoformat(dl_str):
                    is_late = True
            except Exception:
                pass

        if r["worker_id"] is not None:
            items.append({
                "id": f"{r['order_id']}-{r['operation_id']}-w-{r['start_time']}",
                "group": r["worker_id"],
                "content": label,
                "start": r["start_time"],
                "end": r["end_time"],
                "title": title,
                "className": "late" if is_late else "normal",
            })
        if r["machine_id"] is not None:
            items.append({
                "id": f"{r['order_id']}-{r['operation_id']}-m-{r['start_time']}",
                "group": r["machine_id"],
                "content": label,
                "start": r["start_time"],
                "end": r["end_time"],
                "title": title,
                "className": "late" if is_late else "normal",
            })
    return {"groups": groups, "items": items}