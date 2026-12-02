"""Read CRA's official national Table 5 mirror on the federal Open Government Portal."""

import csv
import io
import json
import re
from urllib.parse import urlencode

API = "https://open.canada.ca/data/api/3/action/"
QUERY = 'title:("Canada Child Benefit Statistics" OR "Canada Child Benefits Statistics")'


def response(fetch, endpoint, params):
    doc = json.loads(fetch(API + endpoint + "?" + urlencode(params)))
    if not doc.get("success"):
        raise ValueError("Unsuccessful Open Government data response")
    return doc["result"]


def catalogue(fetch, index, minimum):
    result, start = {}, 0
    while True:
        page = response(
            fetch, "package_search", {"q": QUERY, "fq": "organization:cra-arc", "rows": 50, "start": start}
        )
        for package in page["results"]:
            if (
                package["organization"]["name"] != "cra-arc"
                or package.get("program_page_url", {}).get("en") != index
            ):
                continue
            period_match = re.search(r"(\d{4})[-–](\d{4})", package["title"])
            if not period_match:
                continue
            start_year, end_year = map(int, period_match.groups())
            year = start_year - 1
            if year < minimum or end_year != start_year + 1:
                continue
            items = {}
            for item in package["resources"]:
                match = re.search(r"/ccb5-en\.(pdf|csv)$", item["url"])
                label = item["name"].lower().strip()
                if (
                    not match
                    or item["language"] != ["en"]
                    or not label.startswith("table 5:")
                    or not label.endswith("number of dependent children")
                ):
                    continue
                ext = match[1]
                if ext in items:
                    raise ValueError("Duplicate national English Table 5 resource")
                items[ext] = item
            if not items:
                continue
            src, pdf = items["csv"], items["pdf"]
            period = f"{year+1}-{year+2}"
            declared_years = [
                int(tax) for r in (src, pdf) for tax in re.findall(r"/(\d{4})-tax-year/", r["url"])
            ]
            if any(tax != year for tax in declared_years) or year in result:
                raise ValueError("Ambiguous Table 5 geography or benefit year in the portal")
            result[year] = {
                "reference_tax_year": year,
                "benefit_year": period.replace("-", "–"),
                "source": index.removesuffix(".html")
                + f"/canada-child-benefit-statistics-{year}-tax-year.html",
                "csv": (
                    src["url"]
                    if src["url"].startswith("https://www.canada.ca/")
                    else f"https://www.canada.ca/content/dam/cra-arc/prog-policy/stats/ccb-stats/{year}-tax-year/ccb5-en.csv"
                ),
                "pdf": (
                    pdf["url"]
                    if pdf["url"].startswith("https://www.canada.ca/")
                    else f"https://www.canada.ca/content/dam/cra-arc/prog-policy/stats/ccb-stats/{year}-tax-year/ccb5-en.pdf"
                ),
                "portal": "https://open.canada.ca/data/en/dataset/" + package["id"],
                "portal_resource": src["id"],
                "portal_md5": src["hash"],
                "portal_pdf_updated": pdf["metadata_modified"],
                "complete_mirror": src["datastore_active"] is True
                and src["datastore_contains_all_records_of_source_file"] is True,
            }
        start += len(page["results"])
        if start >= page["count"]:
            break
        if not page["results"]:
            raise ValueError("Incomplete Open Government catalogue")
    if not result:
        raise ValueError("No national CCB Table 5 editions found in the Open Government catalogue")
    return result


def mirrored_csv(fetch, resource):
    output = io.StringIO()
    writer = csv.writer(output)
    offset = 0
    fields = None
    while True:
        data = response(
            fetch,
            "datastore_search",
            {"resource_id": resource, "limit": 5000, "offset": offset, "sort": "_id asc"},
        )
        names = [column["id"] for column in data["fields"] if column["id"] != "_id"]
        if fields is None:
            fields = names
            writer.writerow(fields)
        elif fields != names:
            raise ValueError("Mirror column definitions changed while reading")
        for record in data["records"]:
            writer.writerow([record[field] for field in fields])
        offset += len(data["records"])
        if offset == data["total"]:
            return output.getvalue().encode()
        if offset > data["total"] or not data["records"]:
            raise ValueError("The portal mirror did not return its declared row count")
