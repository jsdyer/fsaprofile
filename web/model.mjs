export const amount = new Intl.NumberFormat("en-CA", {
  style: "currency",
  currency: "CAD",
  maximumFractionDigits: 0,
});
export const number = new Intl.NumberFormat("en-CA");
export function prefix(text) {
  const value = String(text ?? "")
    .trim()
    .toUpperCase();
  return /^[ABCEGHJKLMNPRSTVXY]\d[ABCEGHJKLMNPRSTVWXYZ]$/.test(value)
    ? value
    : null;
}
export function records(edition, code, groupIndex) {
  return edition.rows
    .filter((row) => row[0] === code)
    .map((row) => ({
      province: row[1],
      recipients: row[2 + groupIndex * 2],
      thousands: row[3 + groupIndex * 2],
    }));
}
export function display(value, money = false) {
  if (value == null) return "Zero or suppressed";
  return money ? amount.format(value * 1000) : number.format(value);
}
export function difference(left, right) {
  if (left.length !== 1 || right.length !== 1) return null;
  const gap = (key) =>
    left[0][key] == null || right[0][key] == null
      ? null
      : right[0][key] - left[0][key];
  return { recipients: gap("recipients"), thousands: gap("thousands") };
}

// Compare individual CRA rows across editions. A missing row has no bars.
// A suppression in one column does not discard the other metric.
export function historySeries(editions, codes, group, measure) {
  const years = editions.map((edition) => ({
    edition,
    entries: codes.flatMap((code, side) => {
      const rows = records(edition, code, group);
      if (!rows.length) return [{ code, side, province: null, value: null }];
      return rows.map((row) => ({
        code,
        side,
        province: row.province,
        value: row[measure],
      }));
    }),
  }));
  const values = years
    .flatMap((year) => year.entries.map((entry) => entry.value))
    .filter((v) => v != null);
  return { years, maximum: values.length ? Math.max(...values) : null };
}
