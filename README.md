# Museum Atlas

[Museum Atlas](https://coolcode.ca/museumatlas/) is a searchable directory of Canadian museums, galleries and other heritage institutions. Browse the CHIN survey by province or territory, search by institution or subject, and open selected collection links. Searches run in the browser using a bundled snapshot.

<!-- coolcode:guide -->
Browse the museum subject guides to compare regional coverage, download the regional counts or open the underlying museum records. Try a search for Maud Lewis or Pier 21 to find a reviewed collection. The CHIN survey details show what researchers observed in 2022–23, so use the separately reviewed links to explore what is online today.
<!-- /coolcode:guide -->

[Compare museum subjects by province and territory](https://coolcode.ca/museumatlas/subjects/).

## Sources

- Canadian Heritage Information Network (CHIN), Canadian Heritage, [Landscape of Museum Collections Online, named English export](https://open.canada.ca/data/en/dataset/a01d8483-04d4-4428-8ad4-16949f91fe75). Credit also to dataset creators Nguyen Khanh Trang Dang, Stephen Hart, Karine Léonard Brouillet and Nicholas Lobraico. Contains information licensed under the [Open Government Licence – Canada](https://open.canada.ca/en/open-government-licence-canada).
- The export covers 1,870 institutions across 13 jurisdictions. It supplies identifiers, row observation dates, province or territory, discipline codes, the type of collection observed on the institution’s own website and an optional record count. CHIN rounded some counts and excluded collections on shared discovery portals from its website classification. A missing count stays blank. The website column is a Boolean.
- `web/settings.json` contains reviewed institution names, cities, collection links, scope and review dates. The app links out to original institutional pages. The survey and the link review answer different questions. Institution images, contact details and object records remain with their respective publishers.
- `web/data/survey.json` records the source URL, retrieval time in UTC and SHA-256. `dist/data/status.json` reports the source observation range, record counts and number of reviewed links.

## Expand or customize

To add a collection link, find the institution's `MUSE` ID in `web/data/survey.json`. Add an entry under `portals` in `web/settings.json` with a permanent lowercase `slug`, display `name`, `city`, `type`, verified HTTPS `url`, short `summary` and ISO `checked` date. `type` accepts `catalogue`, `browse` or `guide`. An optional `source` links to an institutional page that confirms the destination. Each entry produces a readable institution page and appears in its regional summary and the project sitemap. Put IDs in `featured` to change the first results. `pageSize` controls the number initially visible and added on each Show more click.

The offline build groups the survey’s discipline codes by region for the subject pages and CSV. Each institution counts once per assigned discipline. Rows with no discipline stay in the main directory. The searchable-website count uses CHIN’s sample and collection classifications at observation, while reviewed links describe the separately checked destinations.

Update the survey manually when CHIN releases a new named CSV. Check the official catalogue and adjust the resource reference in `scripts/refresh.py` if needed. The importer validates identifiers, classifications, geography and dates before replacing the snapshot. Keep old commits as the history of previous captures.

```sh
python3 scripts/refresh.py
# Or import a previously downloaded named English resource:
python3 scripts/refresh.py --input /path/to/lmco_ogp_dataset_en_v2.csv
node --test tests/*.test.mjs
python3 -m unittest discover -s tests -v
python3 scripts/build.py
```

The build is offline, with no application dependencies or API keys. To add a new link, review the publisher page and run the tests and build. To check the deployable edition in Chromium, install `tests/browser-requirements.txt`, run `python3 -m playwright install chromium`, then run `python3 tests/browser_smoke.py`.

## Publication

GitHub Pages uses **Settings → Pages → Source → GitHub Actions**. Push a reviewed `main` commit to run the check and publish workflow. Pages serves only `dist/`, including the static collection pages, versioned search assets and `sitemap.xml`. The project inherits `coolcode.ca/museumatlas/` from the account site. The CoolCode hub includes the project sitemap in its index. No scheduled collector is configured for the historical survey.
