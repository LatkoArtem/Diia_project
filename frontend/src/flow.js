// Порядок розмови: яка група полів наступна, який приклад показати, що змінилося

export const nextGroup = (groups, given) => groups.find((g) => g.fields.some((f) => !(f in given)))

/** Приклад для полів групи, на які ще не відповіли. Адреси містять коми, тому їх ділить крапка з комою. */
export function sample(group, given) {
  const answers = group?.example?.filter((_, i) => !(group.fields[i] in given)) ?? []
  return answers.join(answers.some((a) => a.includes(',')) ? '; ' : ', ')
}

/** Перші n вигаданих відповідей на перше запитання: на стартовому екрані видно, як договір заповнюється. */
export function preview(groups, n) {
  const all = groups.slice(0, 1).flatMap((g) => g.fields.map((f, i) => [f, g.example?.[i]?.replace(/[«»]/g, '')]))
  return Object.fromEntries(all.filter(([, value]) => value).slice(0, n))
}

/** Помилки біля полів договору. Якщо в полі вже стоїть правильне значення, невдалу спробу з розмови пояснює лише розмова. */
export const fieldErrors = (old, sent, reply, fromChat) => ({
  ...Object.fromEntries(Object.entries(old).filter(([f]) => !(f in sent))),
  ...Object.fromEntries(reply.errors.filter((e) => !(fromChat && e.field in reply.current_answers)).map((e) => [e.field, e])),
})

/** Глибина номера пункту: «1.» 1, «1.2.» 2, «1.2.1.» 3. Без номера 0. */
export const depth = (number) => number.split('.').filter(Boolean).length

/** Текст для екрана: IBAN групами по чотири (у файл він іде без пробілів), а слово з однієї літери не лишається в кінці рядка. */
export const pretty = (value) => String(value)
  .replace(/\bUA\d{27}\b/g, (iban) => iban.match(/.{1,4}/g).join(' '))
  .replace(/(?<![\p{L}\d’'])(\p{L}) /gu, '$1\u00a0')

/**
 * Порожнє поле забирає собі сусідні розділові знаки й коротке слово перед ним: { field, left: '«', right: '»' }.
 * Тоді лапка не лишається сама в кінці рядка.
 */
export function glue(parts, isEmpty) {
  const out = [...parts]
  const take = (i, pattern) => {
    if (typeof out[i] !== 'string') return ''
    const [found] = pattern.exec(out[i])
    out[i] = out[i].replace(pattern, '')
    return found
  }
  parts.forEach((part, i) => {
    if (part.field && isEmpty(part.field)) out[i] = { ...part, left: take(i - 1, /(?:(?<!\S)\S{1,2}\u00a0)?[«„“"(]*$/), right: take(i + 1, /^[»”“"),.;:]*/) }
  })
  return out
}
