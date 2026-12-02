import { prefix, records, display, difference, number } from "./model.mjs";
const id = (name) => document.getElementById(name);
const params = new URLSearchParams(location.search);
const text = (tag, content) =>
  Object.assign(document.createElement(tag), { textContent: content });
const link = (label, href) => Object.assign(text("a", label), { href });
const option = (value, label) => new Option(label, value);
let data;

function listPrefixes(edition) {
  const list = id("prefixes");
  if (list.dataset.year === String(edition.reference_tax_year)) return;
  const options = [...new Set(edition.rows.map((row) => row[0]))].map((code) =>
    option(code, code),
  );
  list.replaceChildren(...options);
  list.dataset.year = edition.reference_tax_year;
}
function card(code, rows) {
  const article = document.createElement("article");
  article.append(text("h3", code));
  if (!rows.length)
    article.append(
      text("p", "No row for this prefix in the selected edition."),
    );
  for (const row of rows) {
    const dl = document.createElement("dl");
    dl.append(
      text("dt", "Recipients"),
      text("dd", display(row.recipients)),
      text("dt", "Total net payments (CAD)"),
      text("dd", display(row.thousands, true)),
    );
    article.append(text("h4", row.province), dl);
  }
  if (rows.length > 1)
    article.append(
      text("p", "CRA published separate provincial rows for this prefix."),
    );
  return article;
}
function compare() {
  const a = prefix(id("first").value),
    b = prefix(id("second").value);
  const edition = data.editions.find(
    (item) => String(item.reference_tax_year) === id("edition").value,
  );
  listPrefixes(edition);
  if (!a || !b) {
    id("status").textContent =
      "Use a three-character postal prefix, such as B2Y or V3A.";
    id("results").hidden = true;
    return;
  }
  id("first").value = a;
  id("second").value = b;
  const group = Number(id("group").value);
  const left = records(edition, a, group),
    right = records(edition, b, group);
  id("comparison-heading").textContent = `${a} and ${b}`;
  id("period").textContent =
    `Benefit year ${edition.benefit_year} · Reference tax year ${edition.reference_tax_year} · ${data.groups[group]}`;
  id("cards").replaceChildren(card(a, left), card(b, right));
  const gap = difference(left, right);
  const explain = (value, monetary) => {
    if (value == null) return "unavailable";
    if (value === 0) return "no difference at published precision";
    const direction = value > 0 ? "more" : monetary ? "less" : "fewer";
    return `${display(Math.abs(value), monetary)} ${direction}`;
  };
  id("difference").textContent = gap
    ? `${b} compared with ${a} · Recipients: ${explain(gap.recipients, false)}. Net payments: ${explain(gap.thousands, true)}.`
    : "A difference requires one published provincial row for each prefix.";
  id("source-links").replaceChildren(
    link("CRA edition notes", edition.source),
    " · ",
    link("Original Table 5 CSV", edition.csv),
    " · ",
    link("Table 5 PDF and confidentiality notes", edition.pdf),
  );
  if (edition.portal) {
    id("source-links").append(
      " · ",
      link("CRA Open Government dataset", edition.portal),
    );
  }
  const url = new URL(location.href);
  url.search = new URLSearchParams({
    first: a,
    second: b,
    year: edition.reference_tax_year,
    group,
  });
  id("share").href = url.href;
  id("status").textContent =
    `${number.format(new Set(edition.rows.map((row) => row[0])).size)} prefixes in this edition. Table checked ${edition.checked_at.slice(0, 10)} UTC via ${edition.checked_via || "CRA"}. PDF notes read ${(edition.pdf_checked_at || edition.checked_at).slice(0, 10)} UTC.`;
  id("results").hidden = false;
}
async function start() {
  const response = await fetch(new URL("./data/ccb.json", import.meta.url));
  if (!response.ok) throw new Error("Source file unavailable");
  data = await response.json();
  for (const edition of data.editions)
    id("edition").add(option(edition.reference_tax_year, edition.benefit_year));
  data.groups.forEach((group, index) => id("group").add(option(index, group)));
  id("first").value = prefix(params.get("first")) || data.example[0];
  id("second").value = prefix(params.get("second")) || data.example[1];
  if (
    data.editions.some(
      (item) => String(item.reference_tax_year) === params.get("year"),
    )
  )
    id("edition").value = params.get("year");
  if (data.groups.some((_, i) => String(i) === params.get("group")))
    id("group").value = params.get("group");
  id("submit").disabled = false;
  const submit = () => {
    compare();
    if (!id("results").hidden) history.replaceState(null, "", id("share").href);
  };
  id("form").addEventListener("submit", (e) => {
    e.preventDefault();
    submit();
  });
  id("edition").addEventListener("change", submit);
  id("group").addEventListener("change", submit);
  compare();
}
start().catch(() => {
  id("status").textContent =
    "The CRA snapshot could not be loaded. Reload this page or open the worked comparison below.";
});
