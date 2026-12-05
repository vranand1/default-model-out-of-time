/* PDCALC-CORE-BEGIN */
/* Everything in the calculator that can be wrong without anyone seeing it: the scoring arithmetic, the reading of
   typed numbers, and the two examples. No page, no network, no state. tools/build_calculator.py copies this block
   into calculator/index.html, and tests/js_parity.mjs runs the copy in the page against the research rows.
   The arithmetic mirrors pdapp/model.py line for line: ratiosFromItems = ratios_from_items,
   lookup = TransformTable.lookup, score = Model.score. A missing figure is null throughout. */
var PDCalc = (function () {
  "use strict";

  var ITEM_NAMES = ["ta", "tl", "ca", "cl", "debt", "oll", "oll_cur", "ni", "ni_prev", "ebit", "da", "intexp"];

  function clean(value) {
    return (typeof value === "number" && isFinite(value)) ? value : null;
  }
  function add(a, b) { return (a === null || b === null) ? null : a + b; }
  function sub(a, b) { return (a === null || b === null) ? null : a - b; }
  function abs(a) { return a === null ? null : Math.abs(a); }

  /* top / bottom where bottom > 0; missing wherever the bottom is zero, negative or missing */
  function div(top, bottom) {
    if (top === null || bottom === null || !(bottom > 0)) { return null; }
    return top / bottom;
  }

  /* top / (bottom + |top|) for bottom >= 0: between -1 and 1, and +1 or -1 when the bottom is zero */
  function bounded(top, bottom) {
    if (top === null || bottom === null || !(bottom >= 0)) { return null; }
    return div(top, bottom + Math.abs(top));
  }

  function ratiosFromItems(items) {
    var i = {};
    ITEM_NAMES.forEach(function (name) { i[name] = clean(items[name]); });
    var oll = i.oll === null ? 0 : i.oll;              /* an empty lease figure is read as no lease */
    var ollCur = i.oll_cur === null ? 0 : i.oll_cur;
    var taXl = sub(i.ta, oll);
    var ebitda = add(i.ebit, i.da);
    var ratios = {
      roa: div(i.ni, taXl),
      leverage_xl: div(sub(i.tl, oll), taXl),
      ebitda_debt: bounded(ebitda, i.debt),
      int_cover: bounded(i.ebit, i.intexp),
      wc_ta: div(sub(i.ca, sub(i.cl, ollCur)), taXl),
      ni_change: div(sub(i.ni, i.ni_prev), add(abs(i.ni), abs(i.ni_prev)))
    };
    Object.keys(ratios).forEach(function (name) { ratios[name] = clean(ratios[name]); });
    return ratios;
  }

  /* The group a ratio falls in. Boundaries lie halfway between one group's highest value and the next group's
     lowest, and are right-closed: a ratio equal to a boundary goes to the lower group. Beyond either end, the end
     group. A missing ratio takes the missing group, or the model's value for an unseen missing (average risk). */
  function lookup(model, table, ratio) {
    if (ratio === null) {
      if (table.missing) {
        return { label: "missing", low: null, high: null, value: table.missing.value };
      }
      return { label: "missing", low: null, high: null, value: model.missing_unseen };
    }
    var groups = table.groups;
    var index = 0;
    while (index < groups.length - 1 && ratio > (groups[index].high + groups[index + 1].low) / 2) {
      index += 1;
    }
    return groups[index];
  }

  function score(model, ratios) {
    var logOdds = model.constant;
    var inputs = model.inputs.map(function (name) {
      var table = model.tables[name];
      var ratio = clean(ratios[name]);
      var group = lookup(model, table, ratio);
      var coefficient = model.coefficients[name];
      var contribution = coefficient * group.value;
      var outOfRange = null;
      if (ratio !== null) {
        if (ratio < table.groups[0].low) { outOfRange = "below"; }
        else if (ratio > table.groups[table.groups.length - 1].high) { outOfRange = "above"; }
      }
      logOdds += contribution;
      return {
        name: name, label: model.labels[name], ratio: ratio, outOfRange: outOfRange, group: group.label,
        groupCount: table.groups.length, groupLow: group.low, groupHigh: group.high, transform: group.value,
        coefficient: coefficient, contribution: contribution
      };
    });
    return {
      probability: 1 / (1 + Math.exp(-logOdds)), logOdds: logOdds, constant: model.constant, inputs: inputs
    };
  }

  function scoreItems(model, items) {
    return score(model, ratiosFromItems(items));
  }

  /* What a person typed in a box, as a number. An empty box is a missing figure (value null, ok true). "1250",
     "1,234.5", "$ 1 234", "-45", the typographic minus and the accountant's "(45)" are numbers. Anything else is
     not (value null, ok false), and that includes "1234,5": a comma is accepted only between groups of three
     digits, so a decimal comma is never silently read as a thousands separator. */
  function parseAmount(text) {
    var t = String(text === null || text === undefined ? "" : text).trim();
    if (t === "") { return { value: null, ok: true }; }
    var bracketed = /^\(.*\)$/.test(t);
    if (bracketed) { t = t.slice(1, -1); }
    t = t.replace(/[\s$]/g, "").replace(/−/g, "-");
    if (t.indexOf(",") !== -1) {
      if (!/^[-+]?\d{1,3}(,\d{3})+(\.\d*)?$/.test(t)) { return { value: null, ok: false }; }
      t = t.replace(/,/g, "");
    }
    if (!/^[-+]?(\d+\.?\d*|\.\d+)(e[-+]?\d+)?$/i.test(t)) { return { value: null, ok: false }; }
    var value = Number(t);
    if (!isFinite(value)) { return { value: null, ok: false }; }
    return { value: bracketed ? -Math.abs(value) : value, ok: true };
  }

  /* The two "load example" buttons. Made-up round numbers, in millions. Not real companies. */
  var EXAMPLES = {
    steady: { ta: 1000, tl: 550, ca: 420, cl: 230, debt: 250, oll: 50, oll_cur: 10,
              ni: 60, ni_prev: 52, ebit: 95, da: 35, intexp: 14 },
    stretched: { ta: 800, tl: 760, ca: 210, cl: 290, debt: 480, oll: 150, oll_cur: 30,
                 ni: -45, ni_prev: -10, ebit: -5, da: 30, intexp: 42 }
  };

  return { ITEM_NAMES: ITEM_NAMES, EXAMPLES: EXAMPLES, ratiosFromItems: ratiosFromItems, score: score,
           scoreItems: scoreItems, parseAmount: parseAmount };
}());
/* PDCALC-CORE-END */
