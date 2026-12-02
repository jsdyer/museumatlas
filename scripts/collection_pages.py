"""Build Museum Atlas search data and readable collection pages from one snapshot."""
from collections import Counter
import csv
from datetime import date
import hashlib
from html import escape
import json
from pathlib import Path
import re
import unicodedata
from urllib.parse import urlencode, urlsplit
from xml.etree import ElementTree as ET

from refresh import DISCIPLINES, REGIONS, SURVEY_TYPES

PORTAL_TYPES = {'catalogue': 'Search the collection', 'browse': 'Browse online', 'guide': 'Open the collection guide'}
SEARCHABLE = {'A', 'C'}
PAGE_TYPES = {'catalogue': 'online collection', 'browse': 'online highlights', 'guide': 'collection guide'}
COMMITMENTS = '<p data-coolcode-commitments><small>No CoolCode account · No ads · <a href="/about/#our-commitments">How CoolCode works</a></small></p>'


def slug(value):
    value = unicodedata.normalize('NFKD', value).encode('ascii', 'ignore').decode().lower()
    return re.sub(r'[^a-z0-9]+', '-', value).strip('-')


def safe_url(value):
    parsed = urlsplit(value)
    return (parsed.scheme == 'https' and bool(parsed.hostname) and parsed.username is None
            and not any(char.isspace() or char == '\\' for char in value))


def directory(web):
    snapshot = json.loads((web / 'data/survey.json').read_text(encoding='utf-8'))
    config = json.loads((web / 'settings.json').read_text(encoding='utf-8'))
    records = snapshot['records']
    by_id = {record['id']: record for record in records}
    featured, page_size = config['featured'], config['pageSize']
    if type(page_size) is not int or not 3 <= page_size <= 30:
        raise ValueError('settings.json pageSize must be between 3 and 30')
    if len(featured) != len(set(featured)) or set(featured) - config['portals'].keys():
        raise ValueError('settings.json featured must contain unique IDs with collection links')
    used_slugs = set()
    for identifier, portal in config['portals'].items():
        path = portal['slug']
        if identifier not in by_id or path != slug(path) or not path or path in used_slugs:
            raise ValueError(f'Unknown museum ID or duplicate or invalid collection path: {identifier}')
        used_slugs.add(path)
        if (portal['type'] not in PORTAL_TYPES or not all(portal[key].strip() for key in ['name', 'city', 'summary'])
                or not safe_url(portal['url']) or not safe_url(portal.get('source', portal['url']))):
            raise ValueError(f'{identifier}: collection link needs a type, name, city, summary and HTTPS URL')
        date.fromisoformat(portal['checked'])
        by_id[identifier]['portal'] = portal
    rank = {identifier: index for index, identifier in enumerate(featured)}
    records.sort(key=lambda item: (rank.get(item['id'], len(rank)), 'portal' not in item,
                                  slug(item.get('portal', item)['name']), item['id']))
    source = snapshot['source']
    return {
        'records': records, 'source': source, 'catalogue': source['catalogue'],
        'pageSize': page_size, 'featured': featured, 'portalTypes': PORTAL_TYPES,
        'regions': {code: {'name': name, 'slug': slug(name)} for code, name in REGIONS.items()},
        'surveyTypes': SURVEY_TYPES, 'disciplines': DISCIPLINES,
    }


def source_text(data):
    source = data['source']
    return f'''<p>The <a href="{escape(source['catalogue'], quote=True)}">Landscape of Museum Collections Online</a> dataset is published by the Canadian Heritage Information Network (CHIN), Canadian Heritage. The dataset creators are Nguyen Khanh Trang Dang, Stephen Hart, Karine Léonard Brouillet and Nicholas Lobraico. Contains information licensed under the <a href="{escape(source['licence'], quote=True)}">Open Government Licence – Canada</a>. The named source file was retrieved on <time datetime="{source['retrieved'][:10]}">{source['retrieved'][:10]}</time>.</p>
    <p>CHIN classified what researchers observed on institutions’ own websites. Its record totals may be rounded, and institution-hosted totals exclude records on shared portals. Our collection links are reviewed independently and show their own check dates. <a href="{escape(source['guide'], quote=True)}">Read CHIN’s methodology</a>.</p>'''


def survey_text(record):
    record_count = record['onlineRecords']
    count = f'<p>Published count at that visit: {record_count:,} records. The survey sometimes rounded counts.</p>' if record_count is not None else ''
    survey_name = (f'<p>Survey name: {escape(record["name"])}</p>'
                   if record.get('portal', {}).get('name', record['name']) != record['name'] else '')
    return f'<p>{escape(SURVEY_TYPES[record["surveyType"]])} on the institution’s website.</p>{count}{survey_name}'


def record_card(record, data, prefix):
    portal = record.get('portal')
    name = escape(portal['name'] if portal else record['name'])
    if portal:
        name = f'<a href="{prefix}institutions/{portal["slug"]}/">{name}</a>'
    region = REGIONS[record['region']]
    place = f'{portal["city"]}, {region}' if portal else region
    summary = ''
    if portal:
        summary = (f'<p class="description">{escape(portal["summary"])}</p>'
                   f'<p class="destination"><a class="collection-link" href="{escape(portal["url"], quote=True)}">'
                   f'{PORTAL_TYPES[portal["type"]]}</a></p>')
    subjects = ' · '.join(DISCIPLINES[code] for code in record['disciplines'])
    subject_text = f'<p class="subjects">{escape(subjects)}</p>' if subjects else ''
    return f'''<article class="record"><p class="place">{escape(place)}</p><h3>{name}</h3>{subject_text}{summary}
      <details class="survey-detail"><summary>CHIN survey · {escape(record['observed'])}</summary>{survey_text(record)}
      <p>{record['id']} · <a href="{escape(data['catalogue'], quote=True)}">Original CHIN dataset</a></p></details></article>'''


def region_links(data, counts, prefix):
    return ''.join(f'<li><a href="{prefix}{item["slug"]}/">{escape(item["name"])}</a><span>{counts[code]:,}</span></li>'
                   for code, item in sorted(data['regions'].items(), key=lambda entry: slug(entry[1]['name'])))


def static_page(title, description, content, path, tool, prefix):
    canonical = 'https://coolcode.ca' + tool['url'] + path
    return f'''<!doctype html>
<html lang="en-CA"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>{escape(title)} · Museum Atlas</title><meta name="description" content="{escape(description, quote=True)}">
<meta name="referrer" content="no-referrer"><link rel="canonical" href="{escape(canonical, quote=True)}">
<link rel="stylesheet" href="{prefix}style.css"><script defer src="/assets/tool-metrics.js" referrerpolicy="no-referrer"></script></head>
<body data-tool-id="{escape(tool['id'], quote=True)}"><header class="site-header"><div class="wrap header-inner">
<a class="brand" href="https://coolcode.ca/">CoolCode.ca</a><nav aria-label="Museum Atlas"><a href="{prefix}">Museum Atlas</a><a href="{prefix}collections/">All regions</a><a href="{prefix}subjects/">Subjects</a></nav>
</div></header><main class="wrap readable">{content}</main>
<footer class="wrap footer"><a href="{escape(tool['source'], quote=True)}">Source code and data</a>
<a href="{prefix}#sources">How to read the survey</a></footer></body></html>'''


def write_subjects(stage, data, write, years):
    records = data['records']
    overview = []
    export_path = 'data/museum-subjects-by-region.csv'
    with (stage / export_path).open('w', encoding='utf-8', newline='') as output:
        csv_rows = csv.writer(output)
        csv_rows.writerow(['subject', 'region', 'surveyed_institutions', 'searchable_in_survey',
                           'reviewed_collection_links', 'observations_from', 'observations_through'])
        for code, subject in data['disciplines'].items():
            members = [r for r in records if code in r['disciplines']]
            if not members:
                continue
            path = slug(subject)
            overview.append(f'<li><a href="{path}/">{escape(subject)}</a><span>{len(members):,}</span></li>')
            rows = []
            for region, details in data['regions'].items():
                regional = [r for r in members if r['region'] == region]
                searchable = sum(r['surveyType'] in SEARCHABLE for r in regional)
                reviewed = sum('portal' in r for r in regional)
                dates = [r['observed'] for r in regional]
                csv_rows.writerow([subject, details['name'], len(regional), searchable, reviewed,
                                   min(dates, default=''), max(dates, default='')])
                name = escape(details['name'])
                if regional:
                    query = escape(urlencode({'discipline': code, 'region': region}), quote=True)
                    name = f'<a href="../../?{query}#search-form">{name}</a>'
                rows.append(f'<tr><th scope="row">{name}</th><td>{len(regional):,}</td>'
                            f'<td>{searchable:,}</td><td>{reviewed:,}</td></tr>')
            cards = ''.join(record_card(r, data, '../../') for r in members if 'portal' in r)
            examples = f'<h2>Reviewed collection links</h2><div class="results">{cards}</div>' if cards else ''
            title = f'{subject} collections in Canadian museums by province'
            write(f'subjects/{path}/', title,
                  f'Compare {len(members):,} surveyed institutions tagged for {subject.lower()} by province or territory and open the matching records.',
                  f'''<p class="project-name">Museum Atlas · <a href="../">All subjects</a></p>
                  <h1>{escape(subject)} collections in Canadian museums</h1>
                  <p>CHIN recorded {len(members):,} institutions with this subject during its {years} survey.
                  Select a province or territory to see the institutions behind its count.</p>{COMMITMENTS}
                  <table class="subject-counts"><caption>Institutions tagged for {escape(subject.lower())}</caption>
                  <thead><tr><th scope="col">Province or territory</th><th scope="col">Surveyed</th>
                  <th scope="col">Searchable in survey</th><th scope="col">Reviewed links</th></tr></thead>
                  <tbody>{''.join(rows)}</tbody></table>
                  <p>“Searchable in survey” counts institutions where CHIN found a searchable sample or collection
                  on the museum’s website. A reviewed link leads to a catalogue, exhibit or guide checked by Museum Atlas.</p>
                  <p><a href="../../?discipline={code}#search-form">Search all matching institutions</a>
                  · <a href="../../{export_path}" download>Download counts for every subject (CSV)</a></p>
                  {examples}<h2>Source and coverage</h2>{source_text(data)}''', '../../')
    tagged = sum(bool(r['disciplines']) for r in records)
    write('subjects/', 'Canadian museum collections by subject and province',
          'Find museums by collection subject and compare regional survey coverage for archaeology, fine arts, military history, natural sciences and other disciplines.',
          f'''<p class="project-name">Museum Atlas</p><h1>Canadian museum collections by subject</h1>
          <p>Choose a subject to compare provinces and territories, then open the museums in a region.
          CHIN assigned one or more subjects to {tagged:,} of the {len(records):,} surveyed institutions in {years}.</p>{COMMITMENTS}
          <h2>Collection subjects</h2><ul class="region-list">{''.join(overview)}</ul>
          <p>Counts represent institutions. A museum covering fine arts and history appears under both subjects.
          Records without a subject remain in the <a href="../">full directory</a>.</p>
          <p><a href="../{export_path}" download>Download subject counts by province and territory (CSV)</a></p>
          <h2>Source and coverage</h2>{source_text(data)}''', '../')


def write_subpages(stage, data, tool, counts, years):
    paths = ['']

    def write(path, title, description, body, prefix):
        folder = stage / path
        folder.mkdir(parents=True, exist_ok=True)
        (folder / 'index.html').write_text(static_page(title, description, body, path, tool, prefix), encoding='utf-8')
        paths.append(path)

    write_subjects(stage, data, write, years)
    reviewed = [record for record in data['records'] if 'portal' in record]
    institution_links = ''.join(f'<li><a href="../institutions/{r["portal"]["slug"]}/">{escape(r["portal"]["name"])}</a> · {escape(REGIONS[r["region"]])}</li>' for r in reviewed)
    write('collections/', 'Canadian museum collections by province and territory',
          'Browse the Canadian Heritage Information Network survey by province or territory and find reviewed online museum collection links.',
          f'''<p class="project-name">Museum Atlas</p><h1>Canadian museum collections by province and territory</h1>
          <p>Browse {len(data['records']):,} surveyed institutions. Each regional page shows its CHIN survey coverage, reviewed collection links and a filtered search.</p>{COMMITMENTS}
          <h2>All provinces and territories</h2><ul class="region-list">{region_links(data, counts, './')}</ul>
          <h2>Reviewed collection links</h2><ul>{institution_links}</ul><h2>Source</h2>{source_text(data)}''', '../')
    for code, region in data['regions'].items():
        name = region['name']
        records = [record for record in data['records'] if record['region'] == code]
        searchable = [r for r in records if r['surveyType'] in SEARCHABLE]
        review = [r for r in records if 'portal' in r]
        type_counts = Counter(r['surveyType'] for r in records)
        type_rows = ''.join(f'<div><dt>{escape(SURVEY_TYPES[k])}</dt><dd>{type_counts[k]:,}</dd></div>' for k in SURVEY_TYPES)
        samples = ''.join(f'<li>{escape(r["name"])} · observed {r["observed"]}</li>' for r in searchable[:6])
        cards = ''.join(record_card(r, data, '../../') for r in review)
        if not cards:
            cards = '<p>Use the regional survey search to see the recorded institutions and collection access.</p>'
        search = '../../?' + urlencode({'region': code}) + '#search-form'
        title = f'Museums and online collections in {name}'
        description = f'Explore {counts[code]:,} CHIN museum and heritage institution records in {name}, with survey dates and links to reviewed collections.'
        collection_examples = f'<h2>Examples marked searchable in the survey</h2><ul>{samples}</ul>' if samples else ''
        write(f'collections/{region["slug"]}/', title, description,
              f'''<p class="project-name">Museum Atlas</p><h1>{escape(title)}</h1>
              <p>CHIN surveyed <strong>{counts[code]:,} institutions</strong> in {escape(name)}. At the time, researchers found searchable samples or collections on {len(searchable):,} institution websites.</p>{COMMITMENTS}
              <p><a class="collection-link" href="{escape(search, quote=True)}">Search all {counts[code]:,} institutions in {escape(name)}</a></p>
              <h2>Reviewed collection links</h2><div class="results">{cards}</div>
              <h2>What CHIN observed in the survey</h2><dl>{type_rows}</dl>{collection_examples}
              <h2>Source and coverage</h2>{source_text(data)}''', '../../')
    for record in reviewed:
        portal = record['portal']
        region = data['regions'][record['region']]
        title = f'{portal["name"]} {PAGE_TYPES[portal["type"]]}'
        description = f'Find the {portal["name"]} collection link in {portal["city"]}, {region["name"]}, with its original CHIN survey record.'
        city = f'{portal["city"]}, {region["name"]}'
        proof = (f' · <a href="{escape(portal["source"], quote=True)}">Institution’s collection information</a>'
                 if 'source' in portal else '')
        region_path = f'../../collections/{region["slug"]}/'
        write(f'institutions/{portal["slug"]}/', title, description,
              f'''<p class="project-name">{escape(city)}</p><h1>{escape(title)}</h1><p>{escape(portal['summary'])}</p>{COMMITMENTS}
              <p><a class="collection-link" href="{escape(portal['url'], quote=True)}">{PORTAL_TYPES[portal['type']]}</a>{proof}</p>
              <p class="muted">Link checked {portal['checked']}.</p>
              <h2>CHIN survey record</h2><p>Observed {record['observed']} · {record['id']}</p>{survey_text(record)}
              <p><a href="{region_path}">See other museums in {escape(region['name'])}</a>.</p>
              <h2>Source and coverage</h2>{source_text(data)}''', '../../')
    sitemap = ET.Element('urlset', xmlns='http://www.sitemaps.org/schemas/sitemap/0.9')
    for path in paths:
        ET.SubElement(ET.SubElement(sitemap, 'url'), 'loc').text = 'https://coolcode.ca' + tool['url'] + path
    ET.ElementTree(sitemap).write(stage / 'sitemap.xml', encoding='utf-8', xml_declaration=True)


def build_collection(web, stage, tool, template):
    data = directory(web)
    records = data['records']
    counts = Counter(record['region'] for record in records)
    observed_from = min(record['observed'] for record in records)
    observed_through = max(record['observed'] for record in records)
    years = observed_from[:4] if observed_from[:4] == observed_through[:4] else f'{observed_from[:4]}–{observed_through[2:4]}'
    reviewed = sum('portal' in row for row in records)
    output = json.dumps(data, ensure_ascii=False, separators=(',', ':')).encode('utf-8')
    dataset_file = 'data/directory-' + hashlib.sha256(output).hexdigest()[:12] + '.json'
    (stage / dataset_file).write_bytes(output)
    app = (web / 'app.mjs').read_bytes()
    model = (web / 'model.mjs').read_bytes()
    model_file = 'model-' + hashlib.sha256(model).hexdigest()[:12] + '.mjs'
    (stage / model_file).write_bytes(model)
    app = app.replace(b"'./model.mjs'", f"'./{model_file}'".encode('ascii'))
    script_file = 'app-' + hashlib.sha256(app).hexdigest()[:12] + '.mjs'
    (stage / script_file).write_bytes(app)
    (stage / 'data/status.json').write_text(json.dumps({
        'institutions': len(records), 'regions': len(counts), 'checked_links': reviewed,
        'observed_from': observed_from, 'observed_through': observed_through,
        'retrieved': data['source']['retrieved'][:10],
    }, indent=2) + '\n', encoding='utf-8')
    options = ''.join(f'<option value="{code}">{escape(name)}</option>' for code, name in REGIONS.items())
    disciplines = ''.join(f'<option value="{code}">{escape(name)}</option>' for code, name in DISCIPLINES.items())
    values = {'TOTAL': f'{len(records):,}', 'REVIEWED': str(reviewed), 'SURVEY_YEARS': years,
              'REGION_OPTIONS': options, 'DISCIPLINE_OPTIONS': disciplines,
              'REGION_LINKS': region_links(data, counts, './collections/'), 'SOURCE_TEXT': source_text(data),
              'DEFAULT_CARDS': ''.join(record_card(row, data, './') for row in records[:data['pageSize']]),
              'DIRECTORY_JSON': './' + dataset_file, 'APP_SCRIPT': script_file}
    for token, value in values.items():
        template = template.replace('{{' + token + '}}', value)
    write_subpages(stage, data, tool, counts, years)
    snapshot_url = 'https://coolcode.ca' + tool['url'] + 'data/survey.json'
    source = data['source']
    structured = {'@type': 'Dataset', '@id': snapshot_url + '#dataset',
                  'name': 'Canadian museum and heritage institution survey snapshot',
                  'description': f'{len(records):,} adapted CHIN survey entries with province or territory, discipline, observation date and website collection type.',
                  'spatialCoverage': 'Canada', 'temporalCoverage': observed_from + '/' + observed_through,
                  'isBasedOn': source['catalogue'], 'creator': {'@type': 'Organization', 'name': source['publisher']},
                  'license': source['licence'], 'distribution': {'@type': 'DataDownload', 'encodingFormat': 'application/json', 'contentUrl': snapshot_url}}
    return template, structured
