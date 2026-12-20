"""Convert the official UCI CSV to typed input and independently calculate reference counts."""
import csv
import hashlib
import json
from collections import defaultdict
from datetime import datetime
from pathlib import Path

root = Path(__file__).resolve().parent
source = root / "data" / "SeoulBikeData.csv"
records, excluded = {}, 0
hourly = defaultdict(lambda: [0, 0])
weather = defaultdict(lambda: [0, 0])
source_rows = 0
with source.open(encoding="cp1252", newline="") as handle:
    for row in csv.DictReader(handle):
        source_rows += 1
        hour, rentals = int(row["Hour"]), int(row["Rented Bike Count"])
        day = datetime.strptime(row["Date"], "%d/%m/%Y")
        season, holiday, operating = (row[key].strip() for key in ("Seasons", "Holiday", "Functioning Day"))
        rain = float(row["Rainfall(mm)"])
        snow = float(row["Snowfall (cm)"])
        if (not 0 <= hour <= 23 or rentals < 0 or rain < 0 or snow < 0
                or season not in {"Winter", "Spring", "Summer", "Autumn"}
                or holiday not in {"Holiday", "No Holiday"} or operating not in {"Yes", "No"}):
            raise ValueError(f"Invalid record at CSV row {source_rows + 1}")
        if operating == "No" and rentals:
            raise ValueError("Closed hour has recorded rentals")
        time_key = f"{day:%Y-%m-%d}T{hour:02}:00:00+09:00"
        weekend = day.weekday() >= 5
        day_type = "Weekend/holiday" if weekend or holiday == "Holiday" else "Working day"
        doc = {"_id": time_key, "local_hour": hour, "local_date": f"{day:%Y-%m-%d}",
               "rentals": rentals, "season": season, "day_type": day_type,
               "operating": operating == "Yes", "weather": {"rain_mm": rain, "snow_cm": snow}}
        if time_key in records:
            if doc != records[time_key]:
                raise ValueError(f"Conflicting hour: {time_key}")
            excluded += 1
            continue
        records[time_key] = doc
        if doc["operating"]:
            h = hourly[(day_type, hour)]
            h[0] += 1
            h[1] += rentals
            if 7 <= hour <= 20 and snow == 0:
                w = weather[(season, "Rain" if rain > 0 else "Dry")]
                w[0] += 1
                w[1] += rentals
if not records:
    raise ValueError("Empty input")
(root / "work").mkdir(exist_ok=True)
(root / "results").mkdir(exist_ok=True)
(root / "work" / "observations.json").write_text(json.dumps(list(records.values())), encoding="utf-8")
reference = {"sourceRows": source_rows, "duplicates": excluded, "documents": len(records),
             "operatingHours": sum(record["operating"] for record in records.values()),
             "closedHours": sum(not record["operating"] for record in records.values()),
             "firstLocalDate": min(record["local_date"] for record in records.values()),
             "lastLocalDate": max(record["local_date"] for record in records.values()),
             "sourceSha256": hashlib.sha256(source.read_bytes()).hexdigest(),
             "hourly": [{"day_type": day, "hour": hour, "n": n, "rentals": rentals}
                        for (day, hour), (n, rentals) in sorted(hourly.items())],
             "weather": [{"season": season, "condition": cond, "n": n, "rentals": rentals}
                         for (season, cond), (n, rentals) in sorted(weather.items())]}
(root / "results" / "input_reference.json").write_text(json.dumps(reference, indent=2) + "\n", encoding="utf-8")
print({key: value for key, value in reference.items() if key not in {"hourly", "weather"}})
