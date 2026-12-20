// Run from this assignment directory with mongosh. Refreshes dedicated project collections.
const fs = require("fs");
const stage = db.getSiblingDB("second_circuit_staging");
const clean = db.getSiblingDB("second_circuit");
const fixture = db.getSiblingDB("second_circuit_qa");
const raw = JSON.parse(fs.readFileSync("data/retail_raw.json", "utf8"));
const bad = JSON.parse(fs.readFileSync("data/fixture.json", "utf8"));
const data = {};
const dateFields = ["received_at", "placed_at", "claimed_at"];
const integer = {bsonType: ["int", "long", "double"], minimum: 0, multipleOf: 1};
const schema = {
  stores: {city: {bsonType: "string"}},
  customers: {segment: {enum: ["Consumer", "Small business"]}},
  products: {model: {bsonType: "string"}, category: {enum: ["Laptop", "Phone", "Tablet"]}, list_price_inr: integer},
  units: {store_id: {bsonType: "string"}, product_id: {bsonType: "string"}, received_at: {bsonType: "date"},
    grade: {enum: ["A","B","C"]}, state: {enum: ["available","sold","returned"]}},
  orders: {store_id: {bsonType: "string"}, customer_id: {bsonType: "string"}, placed_at: {bsonType: "date"},
    status: {enum: ["completed","cancelled"]}, total_inr: integer, items: {bsonType: "array", minItems: 1,
      items: {bsonType: "object", required: ["product_id","unit_id","price_inr"],
        properties: {product_id: {bsonType: "string"}, unit_id: {bsonType: ["string","null"]}, price_inr: integer}}}},
  returns: {order_id: {bsonType: "string"}, unit_id: {bsonType: "string"}, claimed_at: {bsonType: "date"},
    refund_inr: integer, reason: {bsonType: "string"}}
};
const counts = {};
let normalizedGrades = 0;
for (const [name, rows] of Object.entries(raw)) {
  stage[name].drop();
  stage[name].insertMany(rows.map(({_id, ...fields}, i) => ({_id: i + 1, source_id: _id, ...fields})));
  const unique = new Map();
  for (const row of rows) {
    const earlier = unique.get(row._id);
    if (earlier && JSON.stringify(earlier) !== JSON.stringify(row)) throw Error("Conflicting ID: " + row._id);
    unique.set(row._id, row);
  }
  data[name] = [...unique.values()].map(row => {
    const doc = {...row};
    for (const field of dateFields.filter(field => field in doc)) {
      doc[field] = new Date(doc[field]);
      if (isNaN(doc[field].getTime())) throw Error("Invalid timestamp: " + doc._id);
    }
    if (name === "units") {
      const grade = doc.grade.trim().toUpperCase();
      normalizedGrades += Number(grade !== doc.grade);
      doc.grade = grade;
    }
    return doc;
  });
  counts[name] = {staging: rows.length, clean: data[name].length, duplicateRows: rows.length - data[name].length};
}

function audit(d) {
  const maps = Object.fromEntries(Object.entries(d).map(([n, rows]) => [n, new Map(rows.map(r => [r._id, r]))]));
  const failures = {unitReferences: 0, invalidGrades: 0, orderReferences: 0, invalidTotals: 0,
    lineReferencesOrLifecycle: 0, duplicatedSales: 0, invalidReturns: 0, duplicatedReturns: 0,
    inventoryReconciliation: 0};
  const sold = new Set(), returned = new Set();
  for (const u of d.units) {
    if (!maps.stores.has(u.store_id) || !maps.products.has(u.product_id)) failures.unitReferences++;
    if (!["A","B","C"].includes(u.grade)) failures.invalidGrades++;
  }
  for (const o of d.orders) {
    if (!maps.stores.has(o.store_id) || !maps.customers.has(o.customer_id)) failures.orderReferences++;
    if (o.total_inr !== o.items.reduce((sum, line) => sum + line.price_inr, 0)) failures.invalidTotals++;
    for (const line of o.items) {
      const unit = maps.units.get(line.unit_id);
      const completed = o.status === "completed";
      if (!maps.products.has(line.product_id) || (completed
        ? !unit || unit.store_id !== o.store_id || unit.product_id !== line.product_id || unit.received_at > o.placed_at
        : line.unit_id !== null)) failures.lineReferencesOrLifecycle++;
      if (completed && unit) {
        if (sold.has(unit._id)) failures.duplicatedSales++;
        sold.add(unit._id);
      }
    }
  }
  for (const r of d.returns) {
    const order = maps.orders.get(r.order_id);
    let line;
    if (order) {
      for (const item of order.items) {
        if (item.unit_id === r.unit_id) line = item;
      }
    }
    if (!line || order.status !== "completed" || r.claimed_at < order.placed_at ||
        (r.claimed_at.getTime() - order.placed_at.getTime()) / 86400000 > 90 ||
        r.refund_inr !== line.price_inr) failures.invalidReturns++;
    if (returned.has(r.unit_id)) failures.duplicatedReturns++;
    returned.add(r.unit_id);
  }
  for (const u of d.units) {
    const state = returned.has(u._id) ? "returned" : sold.has(u._id) ? "sold" : "available";
    if (u.state !== state) failures.inventoryReconciliation++;
  }
  return failures;
}
const stageView = {...data, units: data.units.map((u, i) => ({...u, grade: raw.units[i].grade}))};
const stageAudit = audit(stageView);
const cleanAudit = audit(data);
if (Object.values(cleanAudit).some(Boolean)) throw Error(JSON.stringify(cleanAudit));
const fixtureView = {...data, orders: [...data.orders, ...bad.orders], units: [...data.units, ...bad.units]};
const fixtureAudit = audit(fixtureView);
if (!fixtureAudit.invalidGrades || !fixtureAudit.orderReferences) throw Error("QA fixture was not detected");
for (const [name, rows] of Object.entries(bad)) {
  fixture[name].drop();
  fixture[name].insertMany(rows);
}
for (const [name, docs] of Object.entries(data)) {
  clean[name].drop();
  clean.createCollection(name, {validator: {$jsonSchema: {bsonType: "object",
    required: ["_id", ...Object.keys(schema[name])], properties: {_id: {bsonType: "string"}, ...schema[name]}}}});
  clean[name].insertMany(docs);
}
clean.orders.createIndex({status: 1, placed_at: -1});
clean.units.createIndex({state: 1, received_at: 1, store_id: 1});
clean.returns.createIndex({unit_id: 1}, {unique: true});

const results = {mongoVersion: clean.version(), counts, normalizedGrades, stageAudit, cleanAudit, fixtureAudit};
const insertion = clean.customers.insertOne({_id: "DEMO", segment: "Consumer"});
results.q1_insert = {acknowledged: insertion.acknowledged, id: insertion.insertedId,
  readBack: clean.customers.findOne({_id: "DEMO"})};
clean.customers.deleteOne({_id: "DEMO"});

const productFilter = {category: "Laptop", list_price_inr: {$lte: 30000}};
results.q2_catalog = {n: clean.products.countDocuments(productFilter),
  rows: clean.products.find(productFilter, {_id: 0, model: 1, list_price_inr: 1}).sort({list_price_inr: 1}).toArray()};

results.q3_agedStock = clean.units.aggregate([
  {$match: {state: "available", received_at: {$lte: ISODate("2026-05-01T23:59:00Z")}}},
  {$group: {_id: "$store_id", units: {$sum: 1}}},
  {$lookup: {from: "stores", localField: "_id", foreignField: "_id", as: "store"}},
  {$project: {_id: 0, city: {$first: "$store.city"}, units: 1}},
  {$sort: {units: -1, city: 1}}
]).toArray();

results.q4_cancelled = {n: clean.orders.countDocuments({status: "cancelled"}),
  rows: clean.orders.find({status: "cancelled"}, {_id: 1, placed_at: 1, cancellation_reason: 1})
    .sort({placed_at: -1, _id: 1}).limit(5).toArray()};

results.q5_completedByCategory = clean.orders.aggregate([
  {$match: {status: "completed"}}, {$unwind: "$items"},
  {$lookup: {from: "products", localField: "items.product_id", foreignField: "_id", as: "product"}},
  {$unwind: "$product"},
  {$group: {_id: "$product.category", units: {$sum: 1}, gross_inr: {$sum: "$items.price_inr"}}},
  {$sort: {gross_inr: -1, _id: 1}}
]).toArray();

results.q6_returnsByGrade = clean.units.aggregate([
  {$match: {state: {$in: ["sold","returned"]}}},
  {$group: {_id: "$grade", sold: {$sum: 1}, returned: {$sum: {$cond: [{$eq: ["$state","returned"]}, 1, 0]}}}},
  {$set: {return_pct: {$multiply: [100, {$divide: ["$returned","$sold"]}]}}},
  {$sort: {_id: 1}}
]).toArray();
const example = clean.returns.find().sort({_id: 1}).limit(1).next();
results.trace = {returned: example, serial: clean.units.findOne({_id: example.unit_id}),
  order: clean.orders.findOne({_id: example.order_id})};
const gross = clean.orders.aggregate([
  {$match: {status: "completed"}}, {$group: {_id: null, value: {$sum: "$total_inr"}}}
]).next().value;
const refunds = clean.returns.aggregate([{$group: {_id: null, value: {$sum: "$refund_inr"}}}]).next().value;
if (gross !== results.q5_completedByCategory.reduce((sum, row) => sum + row.gross_inr, 0) ||
    clean.returns.countDocuments() !== results.q6_returnsByGrade.reduce((sum, row) => sum + row.returned, 0)) {
  throw Error("Query outputs fail reconciliation");
}
results.reconciliation = {gross_inr: gross, refunds_inr: refunds, net_inr: gross - refunds};
fs.mkdirSync("results", {recursive: true});
fs.writeFileSync("results/mongodb_results.json", JSON.stringify(results, null, 2) + "\n");
print("MongoDB " + results.mongoVersion + " | Second Circuit");
printjson({counts, normalizedGrades, cleanAudit, q1: results.q1_insert, q2: results.q2_catalog,
  q3: results.q3_agedStock, q4: results.q4_cancelled.n, q5: results.q5_completedByCategory,
  q6: results.q6_returnsByGrade, reconciliation: results.reconciliation});
