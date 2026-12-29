import { useEffect, useRef, useState } from 'react'

/** Поле договору: значення або назва, якщо воно порожнє. Після натискання на його місці з'являється форма. */
function Field({ name, t, lang, info, value, error, active, locked, onSave }) {
  const [draft, setDraft] = useState(null) // null: поле не редагують
  const [saving, setSaving] = useState(false)
  const button = useRef(null)
  const title = info.title[lang]
  const state = `field ${value === undefined ? 'empty' : 'filled'}${active ? ' active' : ''}${error ? ' wrong' : ''}`

  if (locked) return <span className={state}>{title}</span>
  const close = () => {
    setDraft(null)
    setTimeout(() => button.current?.focus())
  }
  const message = error && <span className="error" role="alert">{error.message[lang]}</span>

  if (draft === null) {
    return (
      <span className="place">
        <button ref={button} key={value} type="button" className={state} data-field={name} onClick={() => setDraft(String(error?.value ?? value ?? ''))}
          aria-label={`${title}: ${value ?? t.empty}, ${t.change}`}>{value ?? title}</button>
        {message && <> {message}</>}
      </span>
    )
  }

  async function submit(e) {
    e.preventDefault()
    if (!draft.trim()) return
    setSaving(true)
    const reply = await onSave({ [name]: draft }).catch(() => null)
    setSaving(false)
    if (reply && !reply.errors.length) close()
  }
  return (
    <form className="edit" onSubmit={submit} onKeyDown={(e) => e.key === 'Escape' && close()}>
      <label htmlFor={`edit-${name}`}>{title}</label>
      <input id={`edit-${name}`} lang="uk" autoFocus autoComplete="off" value={draft} onChange={(e) => setDraft(e.target.value)}
        aria-invalid={!!error} aria-describedby={`hint-${name}`} maxLength={500} />
      <span id={`hint-${name}`} className="hint">{message || info.hint?.[lang]}</span>
      <span className="buttons">
        <button className="save" disabled={saving || !draft.trim()}>{t.save}</button>
        <button type="button" onClick={close}>{t.cancel}</button>
      </span>
    </form>
  )
}

export default function Contract({ t, lang, template, answers, errors, active, locked, visible, onSave, after }) {
  const scroll = useRef(null)
  const target = active[0]

  // Договір сам прокручується до полів, про які зараз питають
  useEffect(() => {
    const box = scroll.current
    const field = target && box.querySelector(`[data-field="${target}"]`)
    if (!field || !box.clientHeight) return
    const top = field.getBoundingClientRect().top - box.getBoundingClientRect().top + box.scrollTop - box.clientHeight / 3
    box.scrollTo({ top, behavior: matchMedia('(prefers-reduced-motion: reduce)').matches ? 'auto' : 'smooth' })
  }, [target, visible])

  const paragraph = (p, key) => {
    const text = p.parts.every((part) => typeof part === 'string') ? p.parts.join('') : ''
    const columns = text.includes('\t') ? text.split(/\t+/) : null // рядок підписів: табуляції ділять його на дві сторони
    return (
      <div key={key} className={`p ${p.align} ${p.bold ? 'bold' : ''} ${columns ? 'columns' : ''}`}>
        {p.number && <span className="number">{p.number}</span>}
        {columns ? columns.map((c, i) => <span key={i}>{c}</span>) : (
          <div>
            {p.parts.map((part, i) => typeof part === 'string' ? part : (
              <Field key={i} name={part.field} t={t} lang={lang} info={template.fields[part.field]} value={answers[part.field]}
                error={errors[part.field]} active={active.includes(part.field)} locked={locked} onSave={onSave} />
            ))}
          </div>
        )}
      </div>
    )
  }

  return (
    <section className="contract" aria-label={template.name[lang]}>
      <div className="scroll" ref={scroll} tabIndex={0} role="region" aria-label={template.name[lang]}>
        {!locked && <p className="tip">{t.clickHint}</p>}
        <article className="paper" lang="uk">
          {template.document.map((block, i) => block.cells
            ? <div key={i} className="row">{block.cells.map((cell, j) => <div key={j}>{cell.map(paragraph)}</div>)}</div>
            : paragraph(block, i))}
        </article>
      </div>
      {!locked && <div className="after">{after}</div>}
    </section>
  )
}
