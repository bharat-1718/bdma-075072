"""Validate the raw fixture and independently reproduce the retail metrics in Python."""
import json
from collections import Counter, defaultdict
from datetime import datetime
from pathlib import Path

root = Path(__file__).resolve().parent
raw = json.loads((root / "data" / "retail_raw.json").read_text(encoding="utf-8"))
fixture = json.loads((root / "data" / "fixture.json").read_text(encoding="utf-8"))
clean = {}
for collection, rows in raw.items():
    index = {}
    for row in rows:
        key = row["_id"]
        if key in index and row != index[key]:
            raise ValueError(f"Conflicting ID {key}")
        index[key] = dict(row)
    clean[collection] = index

counts = {name: {"staging": len(rows), "clean": len(clean[name])} for name, rows in raw.items()}
normalized = 0
for unit in clean["units"].values():
    grade = unit["grade"].strip().upper()
    normalized += grade != unit["grade"]
    unit["grade"] = grade
    assert grade in {"A", "B", "C"}
    assert unit["store_id"] in clean["stores"] and unit["product_id"] in clean["products"]
assert any(u["grade"] not in {"A", "B", "C"} for u in fixture["units"])
assert any(o["customer_id"] not in clean["customers"] for o in fixture["orders"])

sold = {}
by_category = defaultdict(lambda: {"units": 0, "gross_inr": 0})
for order in clean["orders"].values():
    assert order["store_id"] in clean["stores"] and order["customer_id"] in clean["customers"]
    assert order["total_inr"] == sum(line["price_inr"] for line in order["items"])
    for line in order["items"]:
        product = clean["products"][line["product_id"]]
        if order["status"] == "cancelled":
            assert line["unit_id"] is None
            continue
        unit = clean["units"][line["unit_id"]]
        assert unit["_id"] not in sold and unit["store_id"] == order["store_id"]
        assert unit["product_id"] == product["_id"] and unit["received_at"] <= order["placed_at"]
        sold[unit["_id"]] = (order, line)
        row = by_category[product["category"]]
        row["units"] += 1
        row["gross_inr"] += line["price_inr"]

returned = {}
for claim in clean["returns"].values():
    key = claim["unit_id"]
    order, line = sold[key]
    age = datetime.fromisoformat(claim["claimed_at"]) - datetime.fromisoformat(order["placed_at"])
    assert 0 <= age.total_seconds() <= 90 * 86400
    assert key not in returned and claim["order_id"] == order["_id"] and claim["refund_inr"] == line["price_inr"]
    returned[key] = claim
for key, unit in clean["units"].items():
    status = "returned" if key in returned else "sold" if key in sold else "available"
    assert unit["state"] == status

aged = Counter(clean["stores"][u["store_id"]]["city"] for u in clean["units"].values()
               if u["state"] == "available" and u["received_at"] <= "2026-05-01T23:59:00Z")
sales_by_grade = Counter(clean["units"][key]["grade"] for key in sold)
returns_by_grade = Counter(clean["units"][key]["grade"] for key in returned)
gross = sum(row["gross_inr"] for row in by_category.values())
refunds = sum(claim["refund_inr"] for claim in returned.values())
sample_claim = clean["returns"]["R0001"]
out = {"counts": counts, "normalized_grades": normalized,
       "completed": sum(order["status"] == "completed" for order in clean["orders"].values()),
       "cancelled": sum(order["status"] == "cancelled" for order in clean["orders"].values()),
       "aged_stock": aged, "completed_by_category": by_category,
       "returns_by_grade": {g: {"sold": n, "returned": returns_by_grade[g],
                                "return_pct": 100 * returns_by_grade[g] / n}
                            for g, n in sorted(sales_by_grade.items())},
       "gross_inr": gross, "refunds_inr": refunds, "net_inr": gross - refunds,
       "sample_claim": sample_claim}
(root / "results").mkdir(exist_ok=True)
(root / "results" / "python_reference.json").write_text(json.dumps(out, indent=2) + "\n", encoding="utf-8")

mongo = root / "results" / "mongodb_results.json"
if mongo.exists():
    result = json.loads(mongo.read_text(encoding="utf-8"))
    assert result["q4_cancelled"]["n"] == out["cancelled"]
    assert {r["city"]: r["units"] for r in result["q3_agedStock"]} == aged
    assert {r["_id"]: {k: r[k] for k in ("units", "gross_inr")}
            for r in result["q5_completedByCategory"]} == by_category
    assert all(abs(row["return_pct"] - out["returns_by_grade"][row["_id"]]["return_pct"]) < 1e-9
               for row in result["q6_returnsByGrade"])
    print("MongoDB output matches the Python reference metrics.")
print(f"Validated {counts['orders']['clean']:,} orders, {len(sold):,} sold serials and {len(returned):,} returns.")
print(f"Removed {counts['orders']['staging'] - counts['orders']['clean']} repeated order; normalized {normalized} grade.")
print(f"Aged stock by city: {dict(aged)}")
print(f"Gross INR {gross:,} | Refunds INR {refunds:,} | Net INR {gross-refunds:,}")
