const SEARCHABLE = new Set(['A', 'C']);
const collator = new Intl.Collator('en-CA', { sensitivity: 'base', numeric: true });

export function normalize(value) {
  return String(value ?? '').normalize('NFKD').replace(/\p{Mark}/gu, '')
    .toLowerCase().replace(/['’]/g, '').replace(/[^\p{Letter}\p{Number}]+/gu, ' ').trim();
}

export function prepareRecords(data) {
  const rank = new Map(data.featured.map((id, index) => [id, index]));
  return data.records.map(record => ({
    ...record,
    search: normalize([record.name, record.portal?.name, record.portal?.city, record.portal?.summary, record.id,
      record.region, data.regions[record.region].name,
      ...record.disciplines.map(code => data.disciplines[code])].join(' ')),
  })).sort((a, b) => (rank.get(a.id) ?? Infinity) - (rank.get(b.id) ?? Infinity)
    || Number(Boolean(b.portal)) - Number(Boolean(a.portal))
    || collator.compare(a.portal?.name ?? a.name, b.portal?.name ?? b.name)
    || a.id.localeCompare(b.id));
}

export function filterRecords(records, {query = '', region = '', access = '', discipline = ''} = {}) {
  const words = normalize(query).split(' ').filter(Boolean);
  return records.filter(record => {
    if (region && record.region !== region) return false;
    if (discipline && !record.disciplines.includes(discipline)) return false;
    if (access === 'reviewed' && !record.portal) return false;
    if (access === 'catalogue' && record.portal?.type !== 'catalogue') return false;
    if (access === 'survey-searchable' && !SEARCHABLE.has(record.surveyType)) return false;
    return words.every(word => record.search.includes(word));
  });
}
