import { prefix, records, display, difference, number, historySeries } from "./model.mjs";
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
  const provinces = new Map();
  for (const [code, province] of edition.rows) {
    if (!provinces.has(code)) provinces.set(code, []);
    provinces.get(code).push(province);
  }
  const options = Array.from(provinces, ([code, regions]) =>
    option(code, code + " · " + regions.join(" / ")),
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
function renderYears(codes, group, current) {
  const measure = id("measure").value;
  const money = measure === "thousands";
  const { years, maximum } = historySeries(data.editions, codes, group, measure);
  const unit = money ? "Total net payments in CAD" : "Recipient count";
  const scale = maximum == null
    ? "No values to plot for this selection"
    : `Scale 0 to ${display(maximum, money)}`;
  id("scale").textContent = `${data.groups[group]} · ${unit} · ${scale}`;
  id("years").replaceChildren(...years.map(({ edition, entries }) => {
    const block = text("section", "");
    const title = text("div", "");
    const year = edition.benefit_year;
    const download = link("Table 5 CSV", edition.csv);
    download.setAttribute("aria-label", `CRA Table 5 CSV for ${year}`);
    title.append(text("strong", year), download);
    title.className = "pair";
    block.append(title);
    if (edition === current) {
      block.className = "selected";
      block.setAttribute("aria-current", "true");
    }
    for (const { code, side, province, value } of entries) {
      const row = text("button", "");
      row.type = "button";
      row.className = side ? "year-row second" : "year-row";
      const label = text("span", code);
      if (province) label.append(text("small", province));
      const amount = province ? display(value, money) : "No published row";
      row.setAttribute("aria-label",
        `View ${year}, ${code} ${province || ""}, ${unit}, ${amount}`);
      const track = text("span", "");
      if (value != null && maximum > 0) {
        const fill = text("span", "");
        track.className = "track";
        fill.style.width = `${value * 100 / maximum}%`;
        track.append(fill);
      }
      row.append(label, track, text("strong", amount));
      row.addEventListener("click", () => {
        id("edition").value = edition.reference_tax_year;
        submit(true);
      });
      block.append(row);
    }
    return block;
  }));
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
  renderYears([a, b], group, edition);
  const gap = difference(left, right);
  const note = id("difference");
  if (!gap) {
    note.textContent = "A difference requires one published provincial row for each prefix.";
  } else {
    const { recipients, thousands } = gap;
    let people = "The recipient difference is unavailable.";
    let payments = "Net payments cannot be compared.";
    if (recipients != null) {
      people = recipients === 0
        ? "Recipient counts match at published precision."
        : `${b} had ${display(Math.abs(recipients))} ${recipients > 0 ? "more" : "fewer"} recipients than ${a}.`;
    }
    if (thousands != null) {
      payments = thousands === 0
        ? "Net payments match at published precision."
        : `Net payments in ${b} were ${display(Math.abs(thousands), true)} ${thousands > 0 ? "higher" : "lower"} than in ${a}.`;
    }
    note.textContent = people + " " + payments;
  }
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
function submit(openResult = false) {
  compare();
  if (id("results").hidden) return;
  history.replaceState(null, "", id("share").href);
  if (openResult) {
    id("comparison-heading").focus({ preventScroll: true });
    id("results").scrollIntoView({ block: "start" });
  }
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
  for (const button of ["submit", "swap", "example"]) id(button).disabled = false;
  for (const field of [id("first"), id("second")]) {
    field.addEventListener("focus", () => field.select());
    field.addEventListener("input", () => {
      id("results").hidden = true;
      id("status").textContent = "Choose Compare to update the figures.";
    });
  }
  id("swap").addEventListener("click", () => {
    const first = id("first"), second = id("second");
    [first.value, second.value] = [second.value, first.value];
    submit();
  });
  id("example").addEventListener("click", () => {
    [id("first").value, id("second").value] = data.example;
    id("edition").selectedIndex = 0;
    id("group").selectedIndex = 0;
    id("measure").selectedIndex = 0;
    submit();
  });
  id("form").addEventListener("submit", (e) => {
    e.preventDefault();
    submit(true);
  });
  id("edition").addEventListener("change", () => submit());
  id("group").addEventListener("change", () => submit());
  id("measure").addEventListener("change", compare);
  compare();
}
start().catch(() => {
  id("status").textContent =
    "The CRA snapshot could not be loaded. Reload this page or open the worked comparison below.";
});
