"""Generate reproducible, fictional retail records and a separate QA fixture."""
import argparse
import json
import random
from datetime import datetime, timedelta, timezone
from pathlib import Path

parser = argparse.ArgumentParser()
parser.add_argument("--seed", type=int, default=2026)
args = parser.parse_args()
rng = random.Random(args.seed)
out = Path(__file__).resolve().parent / "data"
out.mkdir(exist_ok=True)

def date_string(value):
    return value.isoformat().replace("+00:00", "Z")

stores = [{"_id": f"S{i}", "city": city}
          for i, city in enumerate(["Delhi", "Noida", "Gurugram"], 1)]
customers = [{"_id": f"C{i:04}", "segment": rng.choice(["Consumer", "Small business"])}
             for i in range(1, 451)]
catalog = {
    "Laptop": (["Aspen 13", "Maple 14", "Cedar 15"], [24000, 29000, 35000]),
    "Phone": (["Quartz 5", "Onyx 6", "Opal 7"], [11000, 14500, 18000]),
    "Tablet": (["Iris Mini", "Iris One", "Iris Pro"], [12000, 16000, 21000]),
}
products = []
for category, (names, prices) in catalog.items():
    for name, price in zip(names, prices):
        products.append({"_id": f"P{len(products)+1:02}", "category": category,
                         "model": name, "list_price_inr": price})

units, orders, returns = [], [], []
start = datetime(2026, 1, 1, tzinfo=timezone.utc)
as_of = datetime(2026, 6, 30, 23, 59, tzinfo=timezone.utc)
def unit(store, product, received):
    record = {"_id": f"U{len(units)+1:05}", "store_id": store["_id"],
              "product_id": product["_id"], "received_at": date_string(received),
              "grade": rng.choices(["A", "B", "C"], [45, 40, 15])[0], "state": "available"}
    units.append(record)
    return record

for i in range(1, 1201):
    sold = rng.random() >= .10
    store = rng.choices(stores, [42, 33, 25])[0]
    placed = start + timedelta(days=rng.randrange(181), minutes=rng.randrange(1440))
    order = {"_id": f"O{i:04}", "store_id": store["_id"],
             "customer_id": rng.choice(customers)["_id"], "placed_at": date_string(placed),
             "status": "completed" if sold else "cancelled", "items": [], "total_inr": 0}
    if not sold:
        order["cancellation_reason"] = rng.choice(["Payment failed", "Customer cancelled"])
    for _ in range(rng.choices([1, 2, 3], [82, 15, 3])[0]):
        product = rng.choice(products)
        if sold:
            device = unit(store, product, placed - timedelta(days=rng.randint(2, 80)))
            device["state"] = "sold"
            serial, grade = device["_id"], device["grade"]
        else:
            serial, grade = None, "A"
        price = round(product["list_price_inr"] * {"A": 1, "B": .88, "C": .75}[grade])
        order["items"].append({"product_id": product["_id"], "unit_id": serial, "price_inr": price})
        order["total_inr"] += price
        if sold and rng.random() < {"A": .035, "B": .08, "C": .15}[grade]:
            claimed = placed + timedelta(days=rng.randint(1, 60))
            if claimed <= as_of:
                device["state"] = "returned"
                returns.append({"_id": f"R{len(returns)+1:04}", "order_id": order["_id"],
                                "unit_id": serial, "claimed_at": date_string(claimed),
                                "reason": rng.choice(["Battery", "Display", "Connectivity"]),
                                "refund_inr": price})
    orders.append(order)
for _ in range(280):
    unit(rng.choice(stores), rng.choice(products), as_of - timedelta(days=rng.randrange(100)))

dataset = {"stores": stores, "customers": customers, "products": products, "units": units,
           "orders": orders, "returns": returns}
raw = {**dataset, "orders": orders + [orders[0]],
       "units": units[:-1] + [{**units[-1], "grade": " b "}]}
(out / "retail_raw.json").write_text(json.dumps(raw, indent=2) + "\n", encoding="utf-8")
(out / "fixture.json").write_text(json.dumps({
    "orders": [{**orders[0], "_id": "QA-ORPHAN", "customer_id": "MISSING"}],
    "units": [{**units[0], "_id": "QA-BAD-GRADE", "grade": "?"}],
}, indent=2) + "\n", encoding="utf-8")
