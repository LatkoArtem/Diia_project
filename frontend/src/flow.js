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

/** Глибина номера пункту: «1.» 1, «1.2.» 2, «1.2.1.» 3. Без номера 0. */
export const depth = (number) => number.split('.').filter(Boolean).length
