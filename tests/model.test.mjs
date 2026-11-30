import assert from 'node:assert/strict';
import { test } from 'node:test';
import { filterRecords, normalize, prepareRecords } from '../web/model.mjs';

const data = {
  featured: ['MUSE0002'],
  regions: { QC: {name: 'Québec'}, NS: {name: 'Nova Scotia'} },
  disciplines: { D: 'Fine arts', E: 'History' },
  records: [
    { id: 'MUSE0001', name: 'Musée d’Art', region: 'QC', disciplines: ['D'], surveyType: 'E', portal: {name: 'Musée d’Art', city: 'Montréal', type: 'catalogue'} },
    { id: 'MUSE0002', name: 'Archives', region: 'NS', disciplines: ['E'], surveyType: 'B', portal: {name: 'Joseph Archive', city: 'Halifax', type: 'guide'} },
    { id: 'MUSE0003', name: 'Provincial Museum', region: 'NS', disciplines: ['E'], surveyType: 'C' },
  ],
};
const records = prepareRecords(data);

test('keeps configured examples first and supports accented names and places', () => {
  assert.equal(records[0].id, 'MUSE0002');
  assert.equal(normalize('Musée d’Art'), 'musee dart');
  assert.deepEqual(filterRecords(records, {query: 'montreal dart', region: 'QC', discipline: 'D'}).map(r => r.id), ['MUSE0001']);
  assert.equal(filterRecords(records, {query: 'montreal', region: 'NS'}).length, 0);
});

test('survey searchability and present-day links use distinct filters', () => {
  assert.deepEqual(filterRecords(records, {access: 'survey-searchable'}).map(r => r.id), ['MUSE0003']);
  assert.deepEqual(filterRecords(records, {access: 'catalogue'}).map(r => r.id), ['MUSE0001']);
  assert.deepEqual(filterRecords(records, {access: 'reviewed'}).map(r => r.id), ['MUSE0002', 'MUSE0001']);
});
