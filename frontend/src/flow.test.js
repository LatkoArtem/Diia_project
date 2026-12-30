import assert from 'node:assert/strict'
import { test } from 'node:test'
import { depth, nextGroup, preview, sample } from './flow.js'
import { REPLIES, TEXTS } from './texts.js'

const groups = [
  { fields: ['city', 'enterprise', 'date'], example: ['Львів', '«Ромашка»', '15.01.2027'] },
  { fields: ['from', 'to'], example: ['00001, м. Львів', '00002, м. Львів'] },
  { fields: ['own'] },
]

test('the next group is the first one with an unanswered field', () => {
  assert.equal(nextGroup(groups, {}), groups[0])
  assert.equal(nextGroup(groups, { city: 'Львів', enterprise: 'Ромашка', date: '1' }), groups[1])
  assert.equal(nextGroup(groups, { city: 1, enterprise: 1, date: 1, from: 1, to: 1, own: 1 }), undefined)
})

test('an example covers only unanswered fields and keeps addresses apart', () => {
  assert.equal(sample(groups[0], { enterprise: 'Моя' }), 'Львів, 15.01.2027')
  assert.equal(sample(groups[1], {}), '00001, м. Львів; 00002, м. Львів')
  assert.equal(sample(groups[2], {}), '')
  assert.equal(sample(undefined, {}), '')
})

test('the start screen fills the first fields one by one', () => {
  assert.deepEqual(preview(groups, 0), {})
  assert.deepEqual(preview(groups, 2), { city: 'Львів', enterprise: 'Ромашка' })
  assert.deepEqual(Object.keys(preview(groups, 99)), groups[0].fields)
  assert.deepEqual(preview([groups[2]], 5), {})
})

test('the depth of a clause sets its indent', () => {
  assert.deepEqual(['', '1.', '1.2.', '6.11.', '1.2.1.'].map(depth), [0, 1, 2, 2, 3])
})

test('both languages have the same texts', () => {
  assert.deepEqual(Object.keys(TEXTS.uk).sort(), Object.keys(TEXTS.en).sort())
  for (const lang of ['uk', 'en']) for (const [key, text] of Object.entries(TEXTS[lang])) assert.ok(text, `${lang}.${key}`)
})

test('the report about saved fields keeps the order of the contract', () => {
  const titles = { city: { title: { uk: 'Місто', en: 'City' } }, date: { title: { uk: 'Дата', en: 'Date' } } }
  assert.deepEqual(REPLIES.saved(['date', 'city'], titles, { city: 'Львів', date: '15.01.2027' }).map((i) => [i.title.en, i.value]),
    [['City', 'Львів'], ['Date', '15.01.2027']])
  assert.equal(REPLIES.missing(['date', 'city'], titles).en, 'Still needed: City, Date.')
})
