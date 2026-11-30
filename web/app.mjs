import { filterRecords, prepareRecords } from './model.mjs';

const form = document.querySelector('#search-form');
const query = document.querySelector('#search');
const region = document.querySelector('#region');
const access = document.querySelector('#access');
const discipline = document.querySelector('#discipline');
const resultList = document.querySelector('#results');
const status = document.querySelector('#status');
const more = document.querySelector('#more');
const reset = document.querySelector('#reset');
const number = new Intl.NumberFormat('en-CA');

function element(tag, content, className) {
  const node = document.createElement(tag);
  if (content) node.textContent = content;
  if (className) node.className = className;
  return node;
}

function link(label, href, className) {
  const node = element('a', label, className);
  node.href = href;
  return node;
}

function surveyDetails(record, data) {
  const detail = element('details', '', 'survey-detail');
  detail.append(element('summary', `CHIN survey · ${record.observed}`));
  detail.append(element('p', data.surveyTypes[record.surveyType] + ' on the institution’s website.'));
  if (record.onlineRecords !== null) {
    detail.append(element('p', `Published count at that visit: ${number.format(record.onlineRecords)} records. The survey sometimes rounded counts.`));
  }
  if (record.portal?.name && record.portal.name !== record.name) {
    detail.append(element('p', `Survey name: ${record.name}`));
  }
  const provenance = element('p', `${record.id} · `);
  provenance.append(link('Original CHIN dataset', data.catalogue));
  detail.append(provenance);
  return detail;
}

function card(record, data) {
  const article = element('article', '', 'record');
  const place = [record.portal?.city, data.regions[record.region].name].filter(Boolean).join(', ');
  article.append(element('p', place, 'place'));
  const title = element('h3');
  if (record.portal) title.append(link(record.portal.name, `./institutions/${record.portal.slug}/`));
  else title.textContent = record.name;
  article.append(title);
  const subjects = record.disciplines.map(code => data.disciplines[code]).join(' · ');
  if (subjects) article.append(element('p', subjects, 'subjects'));
  if (record.portal) {
    article.append(element('p', record.portal.summary, 'description'));
    const destination = element('p', '', 'destination');
    destination.append(link(data.portalTypes[record.portal.type], record.portal.url, 'collection-link'));
    article.append(destination);
  }
  article.append(surveyDetails(record, data));
  return article;
}

async function main() {
  const response = await fetch(form.dataset.source);
  if (!response.ok) throw new Error(`Directory response ${response.status}`);
  const data = await response.json();
  const records = prepareRecords(data);
  let limit = data.pageSize;

  function restoreFilters() {
    const params = new URLSearchParams(location.search);
    query.value = (params.get('q') ?? '').slice(0, query.maxLength);
    region.value = params.get('region') ?? '';
    access.value = params.get('access') ?? '';
    discipline.value = params.get('discipline') ?? '';
  }

  function render() {
    const filtered = filterRecords(records, {query: query.value, region: region.value,
      access: access.value, discipline: discipline.value});
    const visible = Math.min(filtered.length, limit);
    const cards = filtered.slice(0, visible).map(record => card(record, data));
    resultList.replaceChildren(...cards);
    if (visible === 0) {
      resultList.append(element('p', 'Try a shorter name or clear a filter to search a wider area.', 'empty'));
    }
    const matching = `${number.format(filtered.length)} ${filtered.length === 1 ? 'match' : 'matches'}`;
    status.textContent = filtered.length > visible ? `${matching} · showing ${visible}` : matching;
    more.hidden = visible >= filtered.length;
  }

  function search() {
    const url = new URL(location.href);
    for (const [key, value] of [['q', query.value.trim()], ['region', region.value],
      ['access', access.value], ['discipline', discipline.value]]) {
      if (value) url.searchParams.set(key, value);
      else url.searchParams.delete(key);
    }
    history.replaceState(null, '', url);
    limit = data.pageSize;
    render();
  }

  restoreFilters();
  form.addEventListener('submit', event => { event.preventDefault(); search(); });
  for (const select of [region, access, discipline]) select.addEventListener('change', search);
  reset.addEventListener('click', () => { form.reset(); search(); query.focus(); });
  more.addEventListener('click', () => {
    const firstNew = resultList.children.length;
    limit += data.pageSize;
    render();
    const newHeading = resultList.children[firstNew]?.querySelector('h3');
    if (newHeading) { newHeading.tabIndex = -1; newHeading.focus(); }
  });
  addEventListener('popstate', () => { restoreFilters(); limit = data.pageSize; render(); });
  render();
  reset.hidden = false;
}

main().catch(() => {
  status.textContent = 'The full directory could not load. Browse the saved examples or choose a province or territory.';
});
