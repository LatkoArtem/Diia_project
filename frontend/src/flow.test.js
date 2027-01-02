import assert from 'node:assert/strict'
import { test } from 'node:test'
import { depth, fieldErrors, glue, nextGroup, pretty, preview, sample } from './flow.js'
import { lower, REPLIES, TEXTS } from './texts.js'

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

test('a refused change from the chat does not mark a field that already has a good value', () => {
  const refused = { field: 'name', value: 'ТОВ «Калина»' }
  assert.deepEqual(fieldErrors({}, { name: '' }, { errors: [refused], current_answers: { name: 'Ромашка' } }, true), {})
  assert.deepEqual(fieldErrors({}, { name: '' }, { errors: [refused], current_answers: {} }, true), { name: refused }) // поле порожнє: видно, чого бракує
  assert.deepEqual(fieldErrors({}, { name: '' }, { errors: [refused], current_answers: { name: 'Ромашка' } }, false), { name: refused }) // вікно поля відкрите
  assert.deepEqual(fieldErrors({ name: refused, city: refused }, { name: '' }, { errors: [], current_answers: {} }, true), { city: refused })
})

test('the depth of a clause sets its indent', () => {
  assert.deepEqual(['', '1.', '1.2.', '6.11.', '1.2.1.'].map(depth), [0, 1, 2, 2, 3])
})

test('both languages have the same texts', () => {
  assert.deepEqual(Object.keys(TEXTS.uk).sort(), Object.keys(TEXTS.en).sort())
  for (const lang of ['uk', 'en']) for (const [key, text] of Object.entries(TEXTS[lang])) assert.ok(text, `${lang}.${key}`)
})

const titles = {
  city: { title: { uk: 'Місто', en: 'City' } }, date: { title: { uk: 'Дата договору', en: 'Contract date' } },
  iban: { title: { uk: 'IBAN замовника', en: 'Customer\'s IBAN' } }, name: { title: { uk: 'Назва підприємства', en: 'Company name' } },
}

test('the report about saved fields keeps the order of the contract', () => {
  assert.deepEqual(REPLIES.saved(['date', 'city'], titles, { city: 'Львів', date: '15.01.2027' }).map((i) => [i.title.en, i.value, i.kind]),
    [['City', 'Львів', 'added'], ['Contract date', '15.01.2027', 'added']])
})

test('the report tells a change from a new answer', () => {
  const [city, date] = REPLIES.saved(['city', 'date'], titles, { city: 'Одеса', date: '1' }, { city: 'Львів', date: '1' })
  assert.deepEqual([city.kind, city.old, city.value, date.kind], ['changed', 'Львів', 'Одеса', 'same'])
})

test('a missing field is named inside a normal sentence', () => {
  assert.equal(REPLIES.missing(['date', 'name'], titles).uk, 'Ще потрібні дата договору і назва підприємства.')
  assert.equal(REPLIES.missing(['date', 'name'], titles).en, 'I still need the contract date and the company name.')
  assert.equal(REPLIES.missing(['iban'], titles).uk, 'Лишилося ще одне: IBAN замовника.')
  assert.deepEqual(['ПІБ виконавця', 'Строк дії', 'sum', ''].map(lower), ['ПІБ виконавця', 'строк дії', 'sum', ''])
})

test('a wrong value keeps its own quotation marks readable', () => {
  const error = { field: 'name', value: 'ТОВ «Калина»', message: { uk: 'ні', en: 'no' } }
  assert.equal(REPLIES.wrong([error], titles).uk, 'Назва підприємства, «ТОВ „Калина“»: ні')
  const city = { field: 'city', value: 'Одесі', message: error.message }
  assert.equal(REPLIES.wrong([error, city], titles).en, 'City, “Одесі”: no\nCompany name, “ТОВ «Калина»”: no') // порядок договору
})

test('Ukrainian words agree with numbers', () => {
  const plain = (text) => text.replaceAll('\u00a0', ' ')
  assert.deepEqual([[7, 16], [1, 1], [3, 22], [11, 21]].map((n) => plain(TEXTS.uk.size(...n))),
    ['7 запитань, 16 полів', '1 запитання, 1 поле', '3 запитання, 22 поля', '11 запитань, 21 поле'])
  assert.equal(plain(TEXTS.en.size(1, 2)), '1 question, 2 fields')
})

test('an IBAN is shown in groups of four', () => {
  assert.equal(pretty(`UA${'0'.repeat(26)}1`), 'UA00 0000 0000 0000 0000 0000 0000 1')
  assert.equal(pretty(5), '5')
  assert.equal(pretty('Ромашка. І на строк'), 'Ромашка. І\u00a0на строк')
  assert.equal(pretty('UA123'), 'UA123')
})

test('an empty field keeps its quotation marks and the short word before it', () => {
  const parts = ['Підприємство «', { field: 'name' }, '» в особі ', { field: 'director' }, ', який']
  const shown = glue(parts, () => true)
  assert.deepEqual(shown, ['Підприємство ', { field: 'name', left: '«', right: '»' }, ' в особі ', { field: 'director', left: '', right: ',' }, ' який'])
  assert.deepEqual(glue(parts, () => false), parts)
  assert.deepEqual(glue(['м.\u00a0', { field: 'city' }], () => true), ['', { field: 'city', left: 'м.\u00a0', right: '' }])
})
