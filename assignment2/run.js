// Run from this assignment directory. Rebuilds a uniquely named local analysis collection.
const fs = require("fs");
const target = db.getSiblingDB("seoul_bike_demand");
const coll = target.observations;
const records = JSON.parse(fs.readFileSync("work/observations.json", "utf8"));
const reference = JSON.parse(fs.readFileSync("results/input_reference.json", "utf8"));
coll.drop();
target.createCollection("observations", {validator: {$jsonSchema: {
  bsonType: "object",
  required: ["_id","local_date","local_hour","observed_at","rentals","season","day_type","operating","weather"],
  properties: {
    _id: {bsonType: "string"}, local_date: {bsonType: "string"}, observed_at: {bsonType: "date"},
    local_hour: {bsonType: ["int","long","double"], minimum: 0, maximum: 23, multipleOf: 1},
    rentals: {bsonType: ["int","long","double"], minimum: 0, multipleOf: 1},
    season: {enum: ["Winter","Spring","Summer","Autumn"]},
    day_type: {enum: ["Working day","Weekend/holiday"]}, operating: {bsonType: "bool"},
    weather: {bsonType: "object", required: ["rain_mm","snow_cm"], properties: {
      rain_mm: {bsonType: ["int","long","double"], minimum: 0},
      snow_cm: {bsonType: ["int","long","double"], minimum: 0}}}
  }
}}});
for (let i = 0; i < records.length; i += 500) {
  coll.insertMany(records.slice(i,i+500).map(doc => ({...doc, observed_at: new Date(doc._id)})));
}
coll.createIndex({observed_at: 1}, {unique: true});
coll.createIndex({operating: 1, local_hour: 1});
const hourly = coll.aggregate([
  {$match: {operating: true}},
  {$group: {_id: {day_type: "$day_type", hour: "$local_hour"}, n: {$sum: 1},
    rentals: {$sum: "$rentals"}, mean: {$avg: "$rentals"}}},
  {$sort: {"_id.day_type": 1, "_id.hour": 1}},
  {$project: {_id: 0, day_type: "$_id.day_type", hour: "$_id.hour", n: 1, rentals: 1, mean: 1}}
]).toArray();
const weather = coll.aggregate([
  {$match: {operating: true, local_hour: {$gte: 7, $lte: 20}, "weather.snow_cm": 0}},
  {$group: {_id: {season: "$season", condition: {$cond: [{$gt: ["$weather.rain_mm", 0]}, "Rain","Dry"]}},
    n: {$sum: 1}, rentals: {$sum: "$rentals"}, mean: {$avg: "$rentals"}}},
  {$sort: {"_id.season": 1, "_id.condition": 1}},
  {$project: {_id: 0, season: "$_id.season", condition: "$_id.condition", n: 1, rentals: 1, mean: 1}}
]).toArray();

function verify(rows, expected, keyFor) {
  const byKey = new Map(expected.map(row => [keyFor(row), row]));
  if (rows.length !== byKey.size) throw Error("Unexpected group count");
  for (const row of rows) {
    const ref = byKey.get(keyFor(row));
    if (!ref || row.n !== ref.n || row.rentals !== ref.rentals || Math.abs(row.mean - ref.rentals/ref.n) > 1e-9) {
      throw Error("Python reconciliation failed: " + JSON.stringify(row));
    }
  }
}
verify(hourly, reference.hourly, row => JSON.stringify([row.day_type, row.hour]));
verify(weather, reference.weather, row => JSON.stringify([row.season, row.condition]));
const documents = coll.countDocuments(), closedHours = coll.countDocuments({operating: false});
if (documents !== reference.documents || closedHours !== reference.closedHours ||
    hourly.reduce((sum, row) => sum + row.n, 0) !== reference.operatingHours) throw Error("Scope mismatch");

const minimumHours = 30;
const seasonComparison = ["Winter","Spring","Summer","Autumn"].map(season => {
  const rain = weather.find(row => row.season === season && row.condition === "Rain");
  const dry = weather.find(row => row.season === season && row.condition === "Dry");
  return {season, rain, dry, eligible: Boolean(rain && dry && rain.n >= minimumHours && dry.n >= minimumHours),
    lower_pct: rain && dry && dry.mean > 0 ? 100 * (1 - rain.mean / dry.mean) : null};
});
const peaks = ["Working day","Weekend/holiday"].map(type =>
  hourly.filter(row => row.day_type === type).sort((a,b) => b.mean-a.mean || a.hour-b.hour)[0]);
const out = {mongoVersion: target.version(), documents, closedHours, minimumHours,
  verifiedGroups: hourly.length + weather.length, hourly, weather, peaks, seasonComparison};
fs.writeFileSync("results/mongodb_results.json", JSON.stringify(out, null, 2) + "\n");
print("MongoDB " + out.mongoVersion + " | Seoul Bike Sharing Demand");
printjson({documents, closedHours, verifiedGroups: out.verifiedGroups, peaks, minimumHours, seasonComparison});
