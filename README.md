# FSA Profile

[Compare Canada Child Benefit by postal prefix](https://coolcode.ca/fsaprofile/) or [read the B2Y and V3A comparison](https://coolcode.ca/fsaprofile/b2y-v3a-child-benefit/). Enter two Canadian three-character forward sortation areas, choose a July–June benefit year and compare all recipients or a dependent-child group. Use the share link to reopen the same selections.

<!-- coolcode:guide -->
Compare B2Y and V3A in the 2025–2026 benefit year. B2Y had 1,350 recipients, with $10.353 million issued across the group. Select the preceding benefit year or a dependent-child group to see how the comparison changes. A cell marked zero or suppressed stays unavailable in a difference.
<!-- /coolcode:guide -->

**Across benefit years** plots the selected recipient group for each retained CRA edition. Choose recipient counts or total net payments. The bars share a zero baseline and end at the largest published figure in that view. Every province has a separate row. Unreported and suppressed values have no bars. Select a row to open that edition in the comparison, or follow its Table 5 CSV link to check the source.

Use the arrows between the prefixes to reverse the comparison. **Reset example** restores the configured pair, latest benefit year, all recipients and count view. The link saves the two prefixes, benefit year and recipient group. The chart always opens on counts.

## Reading the figures

The [Canada Revenue Agency’s CCB edition index](https://www.canada.ca/en/revenue-agency/programs/about-canada-revenue-agency-cra/income-statistics-gst-hst-statistics/canada-child-benefit-statistics.html) links the national Table 5 CSV and companion PDF for each benefit year. The retained editions cover the 2024–2025 and 2025–2026 benefit years, based on the 2023 and 2024 tax years. The tool uses CRA’s row for each province and prefix. The earlier edition includes R8A and T9V in two provinces each. Both provincial figures are shown separately, and the tool omits the difference when either selected prefix has multiple provincial rows. A prefix absent from an edition has no published row.

A recipient received at least one payment in the benefit year. Two shared-custody parents can both be counted. Net payments include adjustments. The FSA uses the taxfiler’s mailing postal code. Family size is at the last issuance of the benefit year. “Previously dependent children” identifies recipients whose last dependent aged out or otherwise ceased to qualify before that issuance. Counts are rounded to tens. Source amounts use thousands of Canadian dollars. Multiplying by 1,000 displays the corresponding group total. The Table 5 PDF notes that a `0` also represents confidentiality suppression, including genuine zeroes. The importer stores each such cell as JSON `null`; the app displays **Zero or suppressed** and withholds arithmetic for that cell. Neither suppressed cells nor unstated prefixes are inferred from published totals.

- [CRA 2025–2026 edition and definitions](https://www.canada.ca/en/revenue-agency/programs/about-canada-revenue-agency-cra/income-statistics-gst-hst-statistics/canada-child-benefit-statistics/canada-child-benefit-statistics-2024-tax-year.html) · [Table 5 CSV](https://www.canada.ca/content/dam/cra-arc/prog-policy/stats/ccb-stats/2024-tax-year/ccb5-en.csv) · [PDF footnotes](https://www.canada.ca/content/dam/cra-arc/prog-policy/stats/ccb-stats/2024-tax-year/ccb5-en.pdf)
- [CRA 2024–2025 edition and definitions](https://www.canada.ca/en/revenue-agency/programs/about-canada-revenue-agency-cra/income-statistics-gst-hst-statistics/canada-child-benefit-statistics/canada-child-benefit-statistics-2023-tax-year.html) · [Table 5 CSV](https://www.canada.ca/content/dam/cra-arc/prog-policy/stats/ccb-stats/2023-tax-year/ccb5-en.csv) · [PDF footnotes](https://www.canada.ca/content/dam/cra-arc/prog-policy/stats/ccb-stats/2023-tax-year/ccb5-en.pdf)

The browser loads one published data file. There is no look-up request to CRA when someone types a prefix. The comparison link includes the two accepted prefixes, reference tax year and group. A full postal code is unnecessary. The app does not store inputs locally.

## Expand or customize

Edit `config/sources.json` to change the normal entry example or earliest reference tax year. The collector discovers newer editions in CRA’s national CCB catalogue on the federal Open Government Portal, with the Canada.ca edition index as a fallback when the portal is unreachable. New or changed revisions must pass the original CSV geography, units and PDF confidentiality checks. The snapshot retains their SHA-256 hashes. On repeat checks it can download every row of CRA’s complete official DataStore mirror and compare the normalized rows against the previously PDF-reviewed revision. That route also requires the same publisher CSV checksum, resource identifier and PDF metadata modification time. The timestamp records an actual table check. The separate `pdf_checked_at` records when the PDF itself was last read. It rechecks the listed in-scope editions, preserves an older edition if it drops from the index, and retains the last good snapshot on an unsupported schema or failed request. Earlier releases can use numeric province codes; review the original source and add a tested mapping before lowering the year below 2023. Include the retained years when testing older selections.

Install Python 3.12, Node.js 22 or later and Poppler’s `pdftotext`. The browser, ordinary builds and application tests use the saved data. Refresh manually with the first command, then validate and preview:

```sh
python3 scripts/collect.py
node --test tests/*.test.mjs
python3 -m unittest discover -s tests -v
python3 scripts/build.py
python3 -m pip install -r tests/browser-requirements.txt
python3 -m playwright install chromium
python3 tests/browser_smoke.py
python3 -m http.server 8000 --directory dist
```

The archived snapshot is `snapshots/ccb.json.gz`. `scripts/build.py` writes the static worked article, interactive data, project sitemap and [`data/status.json`](https://coolcode.ca/fsaprofile/data/status.json) containing `checked_at`, edition count and prefix coverage. Inside `data/ccb.json`, each row starts with the prefix and province, followed by count/payment-in-thousands pairs in the order given by `groups`. A date in `checked_at` is a source check; `reference_tax_year` and `benefit_year` describe the underlying observation.

## Publication and checks

`.github/workflows/pages.yml` runs on pull requests, pushes to `main`, manual dispatch and on day 8 of each month at 15:37 UTC. Scheduled runs, dispatches with `refresh=true`, and pushes that change the collector or its source configuration collect the CRA editions. The workflow tests and builds before retaining successful changes with the Actions bot and deploying to GitHub Pages. Configure Pages to use GitHub Actions. Deployments publish `dist/` under `/fsaprofile/` and require no custom domain or API key. Source failures leave the previous deployment available. `.github/workflows/schedule-guard.yml` protects the scheduled workflow and its guard. Register the refresh status probe in the CoolCode hub watchdog with a 40-day tolerance.
