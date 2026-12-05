// The calculator's scoring code against the research rows, without a browser.
//
//     node tests/js_parity.mjs [calculator/index.html] [tests/fixtures/parity_rows.json]
//
// The script takes the scoring code and the model data out of the generated page itself (the block between the
// PDCALC-CORE markers and the JSON data block), so what is tested is what ships. For every fixture row it computes
// the six ratios and the probability from the line items, compares them with the research figures to 1e-9, and
// prints one JSON document with every result; test_calculator.py reads that document and compares it with Python.
// Exit code 0 when every row agrees, 1 otherwise.
import { readFileSync } from "node:fs";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";

const here = dirname(fileURLToPath(import.meta.url));
const pagePath = process.argv[2] ?? join(here, "..", "calculator", "index.html");
const fixturePath = process.argv[3] ?? join(here, "fixtures", "parity_rows.json");
const TOLERANCE = 1e-9;

const page = readFileSync(pagePath, "utf8");
const core = page.match(/\/\* PDCALC-CORE-BEGIN \*\/[\s\S]*?\/\* PDCALC-CORE-END \*\//);
const data = page.match(/<script type="application\/json" id="pd-model">([\s\S]*?)<\/script>/);
if (!core || !data) {
  console.error("The page holds no scoring code block or no model data block: " + pagePath);
  process.exit(2);
}
const PDCalc = new Function(core[0] + "\nreturn PDCalc;")();
const model = JSON.parse(data[1]);
const rows = JSON.parse(readFileSync(fixturePath, "utf8")).rows;

const failures = [];
const worst = { ratio: 0, log_odds: 0, pd: 0 };
const results = rows.map((row) => {
  const ratios = PDCalc.ratiosFromItems(row.items);
  const result = PDCalc.scoreItems(model, row.items);
  for (const name of model.inputs) {
    const got = ratios[name];
    const want = row.raw_ratios[name];
    if ((got === null) !== (want === null)) {
      failures.push(`${row.id}: ${name} is ${got}, research ${want}`);
    } else if (got !== null) {
      const diff = Math.abs(got - want);
      worst.ratio = Math.max(worst.ratio, diff);
      if (diff > TOLERANCE * Math.max(1, Math.abs(want))) {
        failures.push(`${row.id}: ${name} is ${got}, research ${want}`);
      }
    }
  }
  const dz = Math.abs(result.logOdds - row.log_odds);
  const dp = Math.abs(result.probability - row.pd);
  worst.log_odds = Math.max(worst.log_odds, dz);
  worst.pd = Math.max(worst.pd, dp);
  if (dz > TOLERANCE) { failures.push(`${row.id}: log-odds ${result.logOdds}, research ${row.log_odds}`); }
  if (dp > TOLERANCE) { failures.push(`${row.id}: probability ${result.probability}, research ${row.pd}`); }
  return {
    id: row.id,
    ratios,
    groups: Object.fromEntries(result.inputs.map((part) => [part.name, part.group])),
    transform: Object.fromEntries(result.inputs.map((part) => [part.name, part.transform])),
    log_odds: result.logOdds,
    pd: result.probability,
  };
});

// How the page reads what is typed in a box; test_calculator.py holds the expected readings.
const TYPED = ["", "   ", "0", "1250", "1250.5", ".5", "5.", "1,234.5", "1,234,567", "$ 1 234", "-45", "−45", "+45",
  "(45)", "(1,000)", "(-45)", "1e3", "1234,5", "1,23", "1.234,5", "12,3456", "abc", "12abc", "--5", "1e999", "NaN",
  "Infinity", "()"];
const parsed = TYPED.map((text) => [text, PDCalc.parseAmount(text)]);

// The two "load example" buttons, scored by the page's own code.
const examples = Object.fromEntries(Object.entries(PDCalc.EXAMPLES).map(([name, items]) => {
  const result = PDCalc.scoreItems(model, items);
  return [name, { items, ratios: PDCalc.ratiosFromItems(items), log_odds: result.logOdds, pd: result.probability }];
}));

// exitCode, not exit(): the document is longer than a pipe buffer and must be flushed before the process ends
process.exitCode = failures.length === 0 ? 0 : 1;
console.log(JSON.stringify({ rows: results, n: results.length, worst, failures, parsed, examples }));
