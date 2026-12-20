# Seoul Bike Demand | BDMA Assignment 2

**Bharat Singhal · 075072** · [https://github.com/bharat-1718/bdma-075072](https://github.com/bharat-1718/bdma-075072)

This study examines one year of public bike rentals in Seoul. It helps an operations planner choose citywide staffing windows and helps a fleet coordinator decide how to adjust plans during rainy conditions.

## Source and scope

S. Easwaramoorthy (2020), *Seoul Bike Sharing Demand*, UCI Machine Learning Repository, [https://doi.org/10.24432/C5F62R](https://doi.org/10.24432/C5F62R). The original CSV is included under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). The preparation script uses eight source fields and derives analysis labels. The raw CSV remains unchanged.

| ID | Stakeholder and decision | Metric and population |
| --- | --- | --- |
| BP1 | Operations planner selects staffing windows | Mean hourly rentals by Seoul-local hour and working day vs weekend/holiday. Includes only operating hours. |
| BP2 | Fleet coordinator plans for rain | Within each season, compare mean hourly rentals for rainy and dry observations from 07:00 to 20:59. Include operating hours with zero snowfall. Display a season comparison only where each condition has 30 or more observations. |

A rainy hour has recorded rainfall above zero. Weekend/holiday combines Saturday, Sunday and source-marked holidays. One document represents one citywide local-hour observation. _id is the unique ISO timestamp with Korea's +09:00 offset, and observed_at stores the same instant as a BSON date. local_date, local_hour, operating, rentals, day_type and season are stored with embedded weather.rain_mm and weather.snow_cm. There is no station identifier.

## Reproduce

From this folder with Python 3.11+, MongoDB and mongosh:

~~~powershell
python prepare.py
mongosh "mongodb://127.0.0.1:27017" --quiet --file run.js | Tee-Object results/mongosh.txt
~~~

The loader rebuilds **seoul_bike_demand.observations**. Use a local test server or dedicated Atlas project and keep credentials out of Git. Python parses dates as day/month/year, checks source categories and numeric ranges, and deduplicates exact observations by local timestamp. It stops on conflicts or malformed values. MongoDB uses a unique time index, filters eligible records before aggregation, and reconciles every hourly and season/weather bucket against Python. [results/input_reference.json](results/input_reference.json) contains row/closure counts, source hash and independent group totals.

<!-- MONGODB EVIDENCE START -->
## MongoDB execution evidence

The [GitHub Actions run](https://github.com/bharat-1718/bdma-075072/actions/workflows/verify-mongodb.yml) reproduces the analysis on a single-node MongoDB replica set. See the [queries](run.js), [MongoDB results](results/mongodb_results.json), [terminal transcript](results/mongosh.txt), [query output images](results/screenshots/) and [replica status](../replica_status.json). The PNGs render values captured by the live query run.
<!-- MONGODB EVIDENCE END -->

## Limits and submission

This is a historical citywide snapshot. The comparisons describe association and do not control for time-of-day mix, temperature or special events. BP2's observation floor is a display rule, and the same season can contain weather observations from different days and hours. Neither chart supports station-level allocation or a causal claim about rain.

The [one-page report](Assignment2_Report.pdf) includes clickable source links and has an [editable HTML source](Assignment2_Report.html).

**AI disclosure.** ChatGPT Codex drafted preparation, MongoDB queries, charts and documentation. Record the student's own review or changes separately.
