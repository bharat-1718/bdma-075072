# Second Circuit | BDMA Assignment 1

**Bharat Singhal · 075072** · [https://github.com/bharat-1718/bdma-075072](https://github.com/bharat-1718/bdma-075072)

Design a MongoDB operational database for a fictional retailer that sells refurbished devices in Delhi, Noida and Gurugram. Store managers need to find aging stock, finance needs sales and refund reconciliation, and the quality team needs to trace returns to individual serial numbers. The dataset is synthetic and has no personal details.

## Data model and relationships

| Collection | Key fields | Design |
| --- | --- | --- |
| stores | _id, city | Store master shared by orders and units |
| customers | _id, segment | Customer master referenced by orders |
| products | _id, model, category, list_price_inr | Shared catalog, with non-negative whole INR prices |
| units | _id, store_id, product_id, received_at, grade, state | One document per physical serial. Grade A/B/C and state available/sold/returned |
| orders | _id, store_id, customer_id, placed_at, status, total_inr, items | Each embedded line stores product_id, unit_id and price_inr at order time. Cancelled lines have a null unit_id |
| returns | _id, order_id, unit_id, claimed_at, reason, refund_inr | Links a claim to a completed order and serial. One full-value claim per serial |

Orders embed the line items because they are read with the order. Serial records, the shared catalog and customer/store masters are referenced so their lifecycle and metadata can be maintained independently. Money is stored in whole INR for the simulation. Order, receipt and claim timestamps are BSON dates. Cold inventory uses the fixed 30 June 2026 snapshot date. An ER diagram is included in [results/relationship_diagram.png](results/relationship_diagram.png).

## Build and verify

Install Python 3.11+ and MongoDB Community Server with mongosh. From this folder:

~~~powershell
python generate.py
python reference.py
mongosh "mongodb://127.0.0.1:27017" --quiet --file run.js | Tee-Object results/mongosh.txt
python reference.py
~~~

The MongoDB script rebuilds the named collections in **second_circuit_staging**, **second_circuit** and **second_circuit_qa**. Use a local test database server or a dedicated Atlas project and keep any URI credentials out of Git. Staging retains source IDs and a surrogate row key. Cleaning removes exact duplicate records, rejects conflicting duplicates, converts timestamps and standardizes unit grades. The clean collections use JSON Schema validation and indexes for order status/time, unit state/receipt time and unique returns per serial. The raw generator produces one repeat and one noncanonical grade to demonstrate cleaning, plus a separate orphan/invalid-grade fixture to test detection.

| Query | Business use |
| --- | --- |
| Q1 Insert and read a test customer, then remove it | Show that validated writes work |
| Q2 Filter, project, sort and count laptops up to INR 30,000 | Find lower-priced catalog options |
| Q3 Aggregate available units aged 60+ days by store | Decide where to start clearance or stock transfers |
| Q4 Count cancellations and inspect recent reasons | Prioritize a checkout review |
| Q5 Unwind embedded order items and look up product category | Rank gross sales across categories |
| Q6 Compare observed returns by device grade | Decide which grade to sample for quality checks |

The query program includes one worked order/serial/return trace and cross-checks gross sales and return counts. The report uses the independently validated [Python results](results/python_reference.json). The data cleaning and fixture checks also pass in mongosh without a database connection.

<!-- MONGODB EVIDENCE START -->
## MongoDB execution evidence

The [GitHub Actions run](https://github.com/bharat-1718/bdma-075072/actions/workflows/verify-mongodb.yml) reproduces the analysis on a single-node MongoDB replica set. See the [queries](run.js), [MongoDB results](results/mongodb_results.json), [terminal transcript](results/mongosh.txt), [query output images](results/screenshots/) and [replica status](../replica_status.json). The PNGs render values captured by the live query run.
<!-- MONGODB EVIDENCE END -->

## Scope

The fictional sales window is January to June 2026 (seed 2026). Returns show claims observed by the cutoff, so recent sales have shorter follow-up. Grade differences reflect simulated inputs. Gross sales exclude cancelled orders and net sales subtract recorded refunds. Neither measure includes taxes, fees or costs.

## Submission details

The [one-page report](Assignment1_Report.pdf) has an [editable HTML source](Assignment1_Report.html). The raw data, separate QA fixture and reference figures are included.

**AI disclosure.** ChatGPT Codex drafted the example schema, generator, queries, reference calculations, charts and documentation. Record the student's own review or changes separately.
