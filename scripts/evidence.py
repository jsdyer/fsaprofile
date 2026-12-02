"""Offline public evidence and discovery pages from the retained, validated data."""

from html import escape
import json
from xml.etree import ElementTree as XML


def format_value(value, amount=False):
    if value is None:
        return "Zero or suppressed"
    return f"${value * 1000:,}" if amount else f"{value:,}"


def worked(snapshot):
    rows, links = [], []
    for edition in snapshot["editions"]:
        year = edition["reference_tax_year"]
        for code in ("B2Y", "V3A"):
            matches = [row for row in edition["rows"] if row[0] == code]
            if not matches:
                rows.append(
                    f'<tr><th scope="row">{edition["benefit_year"]}</th><td>{year}</td><td>{code}</td><td colspan="3">No published row</td></tr>'
                )
            for _, province, count, amount, *_ in matches:
                rows.append(
                    f'<tr><th scope="row">{edition["benefit_year"]}</th><td>{year}</td><td>{code}</td><td>{escape(province)}</td><td>{format_value(count)}</td><td>{format_value(amount, True)}</td></tr>'
                )
        links.append(
            f'<li>{edition["benefit_year"]} · <a href="{escape(edition["csv"], quote=True)}">Original Table 5 CSV</a> · <a href="{escape(edition["pdf"], quote=True)}">PDF with confidentiality notes</a> · <a href="../?first=B2Y&amp;second=V3A&amp;year={year}&amp;group=0">Open these figures in the comparison</a></li>'
        )
    example = next((e for e in snapshot["editions"] if e["reference_tax_year"] == 2024), None)
    explanation = ""
    if example:
        row = next((r for r in example["rows"] if r[:2] == ["B2Y", "Nova Scotia"]), None)
        if row and row[2] is not None and row[3] is not None:
            explanation = (
                f'<h3>Read the unit beside the number</h3><p>For B2Y in {example["benefit_year"]}, the source gives {row[2]:,} recipients '
                f"and {row[3]:,} in its thousands-of-dollars column. Multiplying by 1,000 gives {format_value(row[3], True)} in net payments "
                "across the group for the benefit year.</p>"
            )
    return (
        '<div class="scroll" role="region" aria-label="CCB figures for B2Y and V3A" tabindex="0"><table><caption>All recipients, rounded counts and total net payments in Canadian dollars</caption>'
        '<thead><tr><th scope="col">Benefit year</th><th scope="col">Reference tax year</th><th scope="col">Prefix</th><th scope="col">Province</th><th scope="col">Recipients</th><th scope="col">Net payments (CAD)</th></tr></thead><tbody>'
        + "".join(rows)
        + "</tbody></table></div>"
        + explanation
        + "<ul>"
        + "".join(links)
        + "</ul>"
    )


def write_data(stage, snapshot, tool, common):
    directory = stage / "data"
    directory.mkdir(exist_ok=True)
    (directory / "ccb.json").write_text(json.dumps(snapshot, ensure_ascii=False, separators=(",", ":")))
    latest = snapshot["editions"][0]
    status = {
        "checked_at": snapshot["checked_at"],
        "latest_benefit_year": latest["benefit_year"],
        "latest_reference_tax_year": latest["reference_tax_year"],
        "edition_count": len(snapshot["editions"]),
        "latest_fsa_count": len({row[0] for row in latest["rows"]}),
        "latest_province_fsa_rows": len(latest["rows"]),
        "index": snapshot["index"],
        "latest_checked_via": latest.get("checked_via"),
        "latest_pdf_checked_at": latest.get("pdf_checked_at"),
    }
    (directory / "status.json").write_text(json.dumps(status, indent=2) + "\n")
    if tool["source"] == "https://github.com/jsdyer/" + tool["id"]:
        base = "https://coolcode.ca" + tool["url"]
        urls = XML.Element("urlset", xmlns="http://www.sitemaps.org/schemas/sitemap/0.9")
        for suffix in ["", *[e["slug"] + "/" for e in common]]:
            XML.SubElement(XML.SubElement(urls, "url"), "loc").text = base + suffix
        XML.ElementTree(urls).write(stage / "sitemap.xml", encoding="utf-8", xml_declaration=True)
