import test from "node:test";
import assert from "node:assert/strict";
import { prefix, records, difference, display, historySeries } from "../web/model.mjs";
const edition = {
  rows: [
    ["R8A", "Manitoba", 500, 4084, 230, 1071],
    ["R8A", "Saskatchewan", 30, 238, null, null],
    ["B2E", "Nova Scotia", null, null, null, null],
    ["V3A", "British Columbia", 4960, 35085, 2190, 9851],
  ],
};
test("accepts valid Canadian prefixes and preserves missing and repeated provincial rows", () => {
  assert.equal(prefix(" x0a "), "X0A");
  assert.equal(prefix("B2Y2A9"), null);
  assert.equal(prefix("D2Y"), null);
  assert.equal(records(edition, "R8A", 1).length, 2);
  assert.equal(records(edition, "R8A", 1)[1].recipients, null);
  assert.deepEqual(records(edition, "A9Z", 0), []);
});
test("money is converted from thousands, suppression and geography survive comparisons", () => {
  assert.equal(display(10353, true), "$10,353,000");
  assert.equal(display(null), "Zero or suppressed");
  assert.equal(display(0), "0");
  const row = (code) => records(edition, code, 0);
  assert.equal(difference(row("R8A"), row("V3A")), null);
  assert.equal(difference([], row("V3A")), null);
  assert.deepEqual(difference(row("B2E"), row("V3A")), {
    recipients: null,
    thousands: null,
  });
  assert.deepEqual(
    difference(
      [{ recipients: 10, thousands: null }],
      [{ recipients: 20, thousands: 10 }],
    ),
    { recipients: 10, thousands: null },
  );
  assert.deepEqual(difference(row("V3A"), row("V3A")), {
    recipients: 0,
    thousands: 0,
  });
});

test("multiple editions use a common maximum without merging provinces or suppressed cells", () => {
  const later = {
    rows: [
      ["R8A", "Manitoba", 520, 4509, 220, 1115],
      ["V3A", "British Columbia", 5220, 37139, 2350, 10710],
    ],
  };
  const codes = ["R8A", "V3A"];
  const counts = historySeries([later, edition], codes, 0, "recipients");
  assert.equal(counts.maximum, 5220);
  assert.deepEqual(counts.years[1].entries.map((e) => e.value), [500, 30, 4960]);
  const payments = historySeries([later, edition], codes, 1, "thousands");
  assert.equal(payments.maximum, 10710);
  assert.deepEqual(payments.years[1].entries.map((e) => e.value), [1071, null, 9851]);
  const unavailable = historySeries([edition], ["A9Z", "B2E"], 0, "recipients");
  assert.equal(unavailable.maximum, null);
  assert.deepEqual(unavailable.years[0].entries.map((e) => e.province), [null, "Nova Scotia"]);
});
