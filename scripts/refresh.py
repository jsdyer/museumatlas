#!/usr/bin/env python3
"""Import selected public fields from CHIN's named museum survey."""
import argparse
import csv
from datetime import datetime, timezone
import hashlib
import io
import json
from pathlib import Path
import re
import tempfile
from urllib.request import Request, urlopen

ROOT = Path(__file__).resolve().parents[1]
CATALOGUE = 'https://open.canada.ca/data/en/dataset/a01d8483-04d4-4428-8ad4-16949f91fe75'
RESOURCE = '65b5c067-a8b5-48f5-aa27-81b943e2b4e9'
DOWNLOAD = f'{CATALOGUE.replace("/en/dataset/", "/dataset/")}/resource/{RESOURCE}/download/lmco_ogp_dataset_en_v2.csv'
GUIDE = 'https://www.canada.ca/en/services/culture/history-heritage/museology-conservation/research-tools/landscape-museum-collections-online.html'
LICENCE = 'https://open.canada.ca/en/open-government-licence-canada'
REGIONS = {
    'AB': 'Alberta', 'BC': 'British Columbia', 'MB': 'Manitoba', 'NB': 'New Brunswick',
    'NL': 'Newfoundland and Labrador', 'NT': 'Northwest Territories', 'NS': 'Nova Scotia',
    'NU': 'Nunavut', 'ON': 'Ontario', 'PE': 'Prince Edward Island', 'QC': 'Québec',
    'SK': 'Saskatchewan', 'YT': 'Yukon',
}
DISCIPLINES = {
    'A': 'Archaeology', 'B': 'Decorative arts and design', 'C': 'Ethnography',
    'D': 'Fine arts', 'E': 'History', 'F': 'Military', 'G': 'Natural sciences',
    'H': 'Science and technology', 'I': 'Social and community studies',
}
SURVEY_TYPES = {
    'A': 'Searchable sample', 'B': 'Browseable sample', 'C': 'Searchable collection',
    'D': 'Browseable collection', 'E': 'No online collection observed',
}
REQUIRED = ('ID', 'Institution Name', 'Province/ Territory', 'Timestamp', 'Discipline(s)',
            'Online Collection Type', 'Number of Online Collection Records')
MAX_BYTES = 5_000_000


def parse(raw):
    reader = csv.DictReader(io.StringIO(raw.decode('utf-8-sig')))
    if not reader.fieldnames or not set(REQUIRED).issubset(reader.fieldnames):
        raise ValueError('Expected the named English CHIN CSV and required survey columns')
    records = []
    seen = set()
    for row in reader:
        identifier, name, region, observed, subjects, access, total = (row[k].strip() for k in REQUIRED)
        if not re.fullmatch(r'MUSE[0-9]+', identifier) or identifier in seen or not name:
            raise ValueError(f'Invalid or duplicate institution identity {identifier!r}')
        seen.add(identifier)
        disciplines = sorted({value.strip() for value in subjects.split(',') if value.strip()})
        if region not in REGIONS or access not in SURVEY_TYPES or set(disciplines) - DISCIPLINES.keys():
            raise ValueError(f'{identifier}: unrecognized survey classification')
        observed = datetime.strptime(observed, '%m/%d/%Y').date().isoformat()
        if total and not re.fullmatch(r'[0-9]+', total):
            raise ValueError(f'{identifier}: unrecognized source record count')
        records.append({'id': identifier, 'name': ' '.join(name.split()), 'region': region,
                        'observed': observed, 'disciplines': disciplines, 'surveyType': access,
                        'onlineRecords': int(total) if total else None})
    return sorted(records, key=lambda r: r['id'])


def snapshot(raw, retrieved):
    records = parse(raw)
    if len(records) < 1000 or {row['region'] for row in records} != set(REGIONS):
        raise ValueError('Incomplete survey: check the row count and coverage of all 13 jurisdictions')
    return {
        'source': {'publisher': 'Canadian Heritage Information Network (CHIN), Canadian Heritage',
                   'title': 'Landscape of Museum Collections Online', 'catalogue': CATALOGUE,
                   'resource': DOWNLOAD, 'guide': GUIDE, 'licence': LICENCE,
                   'retrieved': retrieved, 'sha256': hashlib.sha256(raw).hexdigest()},
        'records': records,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--input', type=Path, help='Use a local copy of the named English CSV')
    args = parser.parse_args()
    if args.input:
        raw = args.input.read_bytes()
    else:
        request = Request(DOWNLOAD, headers={'User-Agent': 'CoolCode Museum Atlas public data importer'})
        with urlopen(request, timeout=45) as response:
            raw = response.read(MAX_BYTES + 1)
    if len(raw) > MAX_BYTES:
        raise ValueError('Survey exceeds 5 MB')
    data = snapshot(raw, datetime.now(timezone.utc).isoformat(timespec='seconds'))
    path = ROOT / 'web/data/survey.json'
    with tempfile.TemporaryDirectory(dir=path.parent) as temporary:
        staged = Path(temporary) / path.name
        staged.write_text(json.dumps(data, ensure_ascii=False, separators=(',', ':')) + '\n', encoding='utf-8')
        staged.replace(path)
    print(f'Imported {len(data["records"]):,} survey rows into {path.relative_to(ROOT)}')


if __name__ == '__main__':
    main()
