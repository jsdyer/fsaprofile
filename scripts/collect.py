"""Retain published national CRA CCB Table 5 editions after checking their PDF notes."""

import csv
from datetime import datetime, timezone
import gzip
from hashlib import sha256
from html.parser import HTMLParser
import io
import json
from pathlib import Path
import re
import subprocess
from urllib.parse import urljoin, urlsplit
from urllib.request import Request, urlopen

ROOT = Path(__file__).resolve().parents[1]
SNAPSHOT = "snapshots/ccb.json.gz"
PROVINCES = {
    "Newfoundland and Labrador",
    "Prince Edward Island",
    "Nova Scotia",
    "New Brunswick",
    "Quebec",
    "Ontario",
    "Manitoba",
    "Saskatchewan",
    "Alberta",
    "British Columbia",
    "Yukon",
    "Nunavut",
    "Northwest Territories",
}
FSA = re.compile(r"[ABCEGHJKLMNPRSTVXY]\d[ABCEGHJKLMNPRSTVWXYZ]")
GROUPS = ("All recipients", "1 child", "2 children", "3 or more children", "Previously dependent children")


class Links(HTMLParser):
    def __init__(self, source):
        super().__init__()
        self.found, self.href, self.parts = [], None, []
        self.feed(source)

    def handle_starttag(self, tag, attrs):
        if tag == "a":
            self.href, self.parts = dict(attrs).get("href"), []

    def handle_data(self, data):
        if self.href:
            self.parts.append(data)

    def handle_endtag(self, tag):
        if tag == "a" and self.href:
            self.found.append((self.href, " ".join(" ".join(self.parts).split())))
            self.href = None


def fetch(url):
    if urlsplit(url).scheme != "https" or urlsplit(url).netloc != "www.canada.ca":
        raise ValueError("Expected an official Canada.ca source")
    with urlopen(
        Request(url, headers={"User-Agent": "CoolCode FSA Profile source check"}), timeout=60
    ) as response:
        if urlsplit(response.url).netloc != "www.canada.ca":
            raise ValueError("Unexpected redirect")
        return response.read()


def editions(index, source, minimum):
    items = {}
    for href, label in Links(source).found:
        match = re.search(r"(\d{4})\s*[-–]\s*(\d{4})\s*\((\d{4}) tax year\)", label, re.I)
        if not match:
            continue
        start, end, tax = map(int, match.groups())
        if tax < minimum:
            continue
        if (start, end) != (tax + 1, tax + 2) or tax in items:
            raise ValueError("Ambiguous CRA reference and benefit period")
        items[tax] = {
            "reference_tax_year": tax,
            "benefit_year": f"{start}–{end}",
            "source": urljoin(index, href),
        }
    if not items:
        raise ValueError("The CRA edition index contained no eligible benefit years")
    return items


def parse_records(raw):
    table = csv.reader(io.StringIO(raw.decode("utf-8-sig")))
    headers = [s.strip().lower() for s in next(table)]
    if len(headers) != 12 or headers[:2] != ["province or territory", "fsa"]:
        raise ValueError("Unexpected geography or table width")
    for i, name in enumerate(GROUPS):
        names = ("grand total", "total, all recipients") if i == 0 else (name.lower(),)
        count, amount = headers[2 + i * 2 : 4 + i * 2]
        if (
            not all(any(column.startswith(n) for n in names) for column in (count, amount))
            or "number" not in count
            or "thousands of dollars" not in amount
        ):
            raise ValueError("Unexpected CRA denominator, units or family group order")
    records, keys, totals = [], set(), set()
    for row in table:
        if not row:
            continue
        if len(row) != 12:
            raise ValueError("Incomplete CRA row")
        province, code = row[:2]
        if code == "Total":
            totals.add(province)
            continue
        if province not in PROVINCES or not FSA.fullmatch(code) or (province, code) in keys:
            raise ValueError("Unexpected or duplicate CRA province/FSA")
        if not all(re.fullmatch(r"\d+", cell.strip()) for cell in row[2:]):
            raise ValueError("Unexpected CRA value or confidentiality notation")
        values = [int(cell) or None for cell in row[2:]]
        if any(value and value % 10 for value in values[::2]):
            raise ValueError("CRA count no longer follows documented rounding")
        records.append([code, province, *values])
        keys.add((province, code))
    if not PROVINCES <= totals or "Canada" not in totals or {r[1] for r in records} != PROVINCES:
        raise ValueError("Missing national or provincial Table 5 coverage")
    return sorted(records)


def verify_notes(pdf):
    text = subprocess.run(
        ["pdftotext", "-layout", "-", "-"], input=pdf, capture_output=True, check=True
    ).stdout.decode()
    notes = " ".join(text.casefold().split()).split("notes:")[-1]
    expected = (
        "counts are rounded to the nearest ten",
        "thousand",
        "suppressed for confidentiality",
        "valid zero",
    )
    if not all(word in notes for word in expected):
        raise ValueError(
            "Review CRA confidentiality, rounding and payment notes before retaining this edition"
        )


def collect(root=ROOT):
    config = json.loads((root / "config/sources.json").read_text())
    index = config["edition_index"]
    current = editions(index, fetch(index).decode(), config["first_reference_tax_year"])
    path = root / SNAPSHOT
    previous = load(root)["editions"] if path.exists() else []
    datasets = {e["reference_tax_year"]: e for e in previous}
    if datasets and max(current) < max(datasets):
        raise ValueError("CRA index lacks the last retained edition")
    now = datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")
    for year, item in sorted(current.items()):
        links = Links(fetch(item["source"]).decode()).found
        for extension in ("csv", "pdf"):
            matches = {
                urljoin(item["source"], href)
                for href, label in links
                if re.match(r"Table 5\s*:", label, re.I)
                and "forward sortation area" in label.lower()
                and urlsplit(href).path.lower().endswith("." + extension)
            }
            if len(matches) != 1:
                raise ValueError(f"Expected one national Table 5 {extension} for {year}")
            item[extension] = matches.pop()
        raw = fetch(item["csv"])
        pdf = fetch(item["pdf"])
        verify_notes(pdf)
        rows = parse_records(raw)
        old_rows = datasets.get(year, datasets.get(year - 1, {})).get("rows", [])
        if old_rows and len(rows) < len(old_rows) * 0.9:
            raise ValueError("Large coverage loss in a retained edition; review the source")
        datasets[year] = {
            **item,
            "checked_at": now,
            "csv_sha256": sha256(raw).hexdigest(),
            "pdf_sha256": sha256(pdf).hexdigest(),
            "rows": rows,
        }
        print(f'{item["benefit_year"]}: {len(rows)} published province/FSA rows')
    snapshot = {
        "checked_at": now,
        "index": index,
        "groups": list(GROUPS),
        "example": config["example_prefixes"],
        "editions": [datasets[year] for year in sorted(datasets, reverse=True)],
    }
    temporary = path.with_suffix(".tmp")
    temporary.parent.mkdir(parents=True, exist_ok=True)
    temporary.write_bytes(
        gzip.compress(json.dumps(snapshot, ensure_ascii=False, separators=(",", ":")).encode(), mtime=0)
    )
    temporary.replace(path)


def load(root=ROOT):
    return json.loads(gzip.decompress((root / SNAPSHOT).read_bytes()))


if __name__ == "__main__":
    collect()
