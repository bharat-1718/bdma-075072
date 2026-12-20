"""Render evidence and one-page reports from successful MongoDB runs."""
from pathlib import Path
from textwrap import wrap
import json

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from pypdf import PdfReader

ROOT = Path(__file__).resolve().parent
REPO = "https://github.com/bharat-1718/bdma-075072"
RUNS = REPO + "/actions/workflows/verify-mongodb.yml"
GREEN = "#176845"

def read(folder, name):
    return json.loads((folder / "results" / name).read_text(encoding="utf-8"))

def capture(folder, filename, title, entries, version):
    """Render the exact output data from the successful MongoDB query run."""
    text = [f"MongoDB {version} | replica set rs0", ""]
    for name, value in entries:
        text += [f"> {name}", *json.dumps(value, ensure_ascii=False, indent=2).splitlines(), ""]
    # Wrap long lines before rendering to preserve the full evidence.
    lines = [part for line in text for part in (wrap(line, 94, subsequent_indent="  ",
                                                   replace_whitespace=False) or [""])]
    figure = plt.figure(figsize=(10, 1.32 + .19*len(lines)), facecolor="#111921")
    figure.text(.045, 1 - .31/figure.get_figheight(), title, color="#a9e5bf",
                fontsize=14, family="DejaVu Sans Mono", weight="bold", va="top")
    for i, line in enumerate(lines):
        figure.text(.045, 1 - (.78+.19*i)/figure.get_figheight(), line,
                    color="#e0efe8", fontsize=10.3, family="DejaVu Sans Mono", va="top")
    directory = folder / "results" / "screenshots"
    directory.mkdir(exist_ok=True)
    (directory / f"{filename}.txt").write_text("\n".join(text), encoding="utf-8")
    figure.savefig(directory / f"{filename}.png", dpi=155)
    plt.close(figure)

def report(folder, index, title, subtitle, blocks, sources):
    file = folder / f"Assignment{index}_Report.pdf"
    figure = plt.figure(figsize=(8.27, 11.69), facecolor="white")
    figure.add_artist(plt.Line2D([.1,.9],[.936,.936],color=GREEN,lw=2,transform=figure.transFigure))
    family = "Liberation Serif"
    figure.text(.10,.904,subtitle,fontsize=11,weight="bold",color=GREEN,family=family)
    figure.text(.10,.860,title,fontsize=26,weight="bold",color="#182823",family=family)
    figure.text(.10,.827,"Bharat Singhal  |  Roll number 075072",fontsize=11.5,color="#51615a",family=family)
    y = .793
    for heading, paragraph in blocks:
        figure.text(.10,y,heading,fontsize=13,weight="bold",color=GREEN,family=family)
        y -= .024
        for line in wrap(paragraph, 91):
            figure.text(.10,y,line,fontsize=11.8,color="#182823",family=family)
            y -= .019
        y -= .022
    figure.text(.10,y,"References and verification",fontsize=13,weight="bold",color=GREEN,family=family)
    y -= .025
    for url in sources:
        figure.text(.10,y,url,fontsize=10.2,color="#345673",family=family,url=url)
        y -= .020
    assert y > .068, f"Report {index} overflows"
    figure.add_artist(plt.Line2D([.1,.9],[.064,.064],color="#ccdad2",lw=.9,transform=figure.transFigure))
    figure.text(.10,.042,"Database Management and Analytics",fontsize=9,color="#51615a",family=family)
    figure.text(.90,.042,"1",fontsize=9,color="#51615a",ha="right",family=family)
    figure.savefig(file)
    plt.close(figure)
    pdf = PdfReader(file)
    assert len(pdf.pages) == 1
    assert [item.get_object()["/A"]["/URI"] for item in pdf.pages[0]["/Annots"]] == sources

    from html import escape
    sections = "".join(f"<h2>{escape(h)}</h2><p>{escape(t)}</p>" for h,t in blocks)
    links = "".join(f'<p><a href="{escape(url)}">{escape(url)}</a></p>' for url in sources)
    file.with_suffix(".html").write_text(
        f'<!doctype html><html lang="en"><meta charset="utf-8"><title>{escape(title)}</title>'
        '<style>@page{size:A4;margin:20mm}body{max-width:690px;margin:30px auto;padding:14px 17px;'
        'border-top:3px solid #176845;font:12pt/1.3 "Times New Roman",serif;color:#182823}'
        'h2{font-size:14pt;color:#176845;margin-bottom:.2em}p{margin:.35em 0}</style>'
        f'<p>{escape(subtitle)}</p><h1>{escape(title)}</h1><p>Bharat Singhal | Roll number 075072</p>'
        f'{sections}<h2>References and verification</h2>{links}</html>\n', encoding="utf-8")

def document_verification(folder, new_text):
    readme = folder / "README.md"
    current = readme.read_text(encoding="utf-8")
    start = "<!-- MONGODB EVIDENCE START -->"
    end = "<!-- MONGODB EVIDENCE END -->"
    block = f"{start}\n{new_text}\n{end}"
    if start in current:
        current = current[:current.index(start)] + block + current[current.index(end)+len(end):]
    else:
        marker = "## Scope" if folder.name == "assignment1" else "## Limits and submission"
        current = current.replace(marker, block + "\n\n" + marker)
        current = current.replace(" A server-backed rerun of the updated queries is pending.", "")
        old = "MongoDB 9.0.8 matched the Python reference for all 56 groups and the counts of all 8,760 documents, including 295 closed hours. The [MongoDB output](results/mongodb_results.json) and [terminal transcript](results/mongosh.txt) record the local run.\n\n"
        current = current.replace(old, "")
    readme.write_text(current, encoding="utf-8")

a1 = ROOT / "assignment1"
a2 = ROOT / "assignment2"
r = read(a1, "mongodb_results.json")
s = read(a2, "mongodb_results.json")
p = read(a1, "python_reference.json")
replica = json.loads((ROOT / "replica_status.json").read_text(encoding="utf-8"))
assert replica["set"] == "rs0" and replica["primary"] is True and replica["members"] == 1
assert all(value == 0 for value in r["cleanAudit"].values())
assert r["reconciliation"] == {key: p[key] for key in ("gross_inr","refunds_inr","net_inr")}
assert r["q4_cancelled"]["n"] == p["cancelled"]
assert s["verifiedGroups"] == 56 and s["documents"] == 8760 and s["closedHours"] == 295

capture(a1, "01_catalog_and_stock", "Second Circuit | Q1-Q3", [
    ("Q1 Insert and read demo customer", r["q1_insert"]),
    ("Q2 Find, project, sort and count catalog products", r["q2_catalog"]),
    ("Q3 Aggregate aged available inventory by city", r["q3_agedStock"]),
], r["mongoVersion"])
capture(a1, "02_sales_and_returns", "Second Circuit | Q4-Q6 and reconciliation", [
    ("Q4 Count cancellations and inspect recent reasons", r["q4_cancelled"]),
    ("Q5 Unwind lines, join products and group completed sales", r["q5_completedByCategory"]),
    ("Q6 Group sold and returned serials by grade", r["q6_returnsByGrade"]),
    ("Gross, refunds and net match independent reference", r["reconciliation"]),
], r["mongoVersion"])
capture(a1, "03_quality_and_serial_trace", "Second Circuit | Quality audit and trace", [
    ("Clean audit failure counts", r["cleanAudit"]),
    ("Separate invalid-record fixture", r["fixtureAudit"]),
    ("Return claim and serial", {k:r["trace"][k] for k in ("returned","serial")}),
    ("Linked order", r["trace"]["order"]["_id"]),
], r["mongoVersion"])
capture(a2, "01_hourly_demand", "Seoul bike demand | BP1", [
    ("Match operating hours, group by day type and hour, and calculate means", {
        "documents":s["documents"], "closedHours":s["closedHours"],
        "verifiedGroups":s["verifiedGroups"], "peaks":s["peaks"]}),
], s["mongoVersion"])
capture(a2, "02_rain_by_season", "Seoul bike demand | BP2", [
    ("Group operating, snow-free daytime hours by season and rainfall", [
        {"season": v["season"], "included": v["eligible"],
         "rain_hours": v["rain"]["n"] if v.get("rain") else 0,
         "dry_hours": v["dry"]["n"] if v.get("dry") else 0,
         "relative_gap_pct": round(v["lower_pct"], 2) if v["lower_pct"] is not None else None}
        for v in s["seasonComparison"]]),
], s["mongoVersion"])

quality = len(r["cleanAudit"])
highest = max(r["q3_agedStock"],key=lambda row: row["units"])
grade = next(row for row in r["q6_returnsByGrade"] if row["_id"]=="C")
working, weekend = s["peaks"]
rain_gap = max((row for row in s["seasonComparison"] if row["eligible"]), key=lambda row: row["lower_pct"])
report(a1, 1, "Second Circuit", "BDMA ASSIGNMENT 1  /  OPERATIONAL DATABASE", [
    ("Business problem", "A fictional Delhi NCR refurbished-electronics retailer needs to identify aged stock, reconcile sales and refunds, and trace returns to individual device serials."),
    ("Data and design", f"The seed-2026 simulation covers three stores and {r['counts']['orders']['clean']:,} orders. Orders embed price snapshots and reference store, customer, product and serial records."),
    ("Cleaning and verification", f"One duplicate order and one noncanonical grade were treated. All {quality} clean-data checks passed on MongoDB {r['mongoVersion']} in a single-node rs0 replica set. The separate QA fixture flagged its seeded anomalies."),
    ("Operational findings", f"{highest['city']} had the most available units aged 60 or more days ({highest['units']}). Grade C had {grade['returned']} returns among {grade['sold']} sold units ({grade['return_pct']:.1f}%). Net sales were INR {r['reconciliation']['net_inr']:,} after recorded refunds."),
    ("Limitations", "The simulated grade differences reflect generator inputs and unequal follow-up. Gross sales exclude cancellations; net sales subtract recorded refunds."),
    ("AI disclosure", "ChatGPT Codex drafted the schema, code, charts and documentation."),
], [REPO, REPO + "/tree/main/assignment1/results", RUNS])
report(a2, 2, "Seoul Bike Rental Demand", "BDMA ASSIGNMENT 2  /  PUBLIC DATA ANALYSIS", [
    ("Business questions", "Which citywide hours merit extra operating cover? How does demand differ between rainy and dry hours within each season?"),
    ("Data and verification", f"The dataset contains {s['documents']:,} recorded hours from December 2017 to November 2018. MongoDB {s['mongoVersion']} on rs0 reconciled all {s['verifiedGroups']} aggregations with Python. Demand analysis excluded {s['closedHours']} closed hours."),
    ("BP1 | Staffing windows", f"Working-day demand peaks at {working['hour']:02}:00 ({working['mean']:,.0f} rentals/hour). Weekend and holiday demand peaks at {weekend['hour']:02}:00 ({weekend['mean']:,.0f} rentals/hour)."),
    ("BP2 | Rain planning", f"The largest eligible rain/dry gap was in {rain_gap['season'].lower()} ({rain_gap['lower_pct']:.1f}% lower in rain). The rule requires 30 observations per group and considers operating, snow-free hours from 07:00 to 20:59."),
    ("Limitations", "The historical citywide data supports staffing checks. Station allocation and causal weather claims require additional evidence."),
    ("AI disclosure", "ChatGPT Codex drafted the data workflow, queries, charts and documentation."),
], [REPO, REPO + "/tree/main/assignment2/results", RUNS, "https://doi.org/10.24432/C5F62R"])

for folder, name in [(a1, "01_catalog_and_stock"), (a2, "01_hourly_demand")]:
    document_verification(folder, f"## MongoDB execution evidence\n\n"
        f"The [GitHub Actions run]({RUNS}) reproduces the analysis on a single-node MongoDB replica set. "
        f"See the [queries](run.js), [MongoDB results](results/mongodb_results.json), "
        f"[terminal transcript](results/mongosh.txt), [query output images](results/screenshots/) and "
        f"[replica status](../replica_status.json). The PNGs render values captured by the live query run.")
