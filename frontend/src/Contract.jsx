import { useEffect, useRef, useState } from 'react'

const smooth = () => (matchMedia('(prefers-reduced-motion: reduce)').matches ? 'auto' : 'smooth')
const find = (box, name) => box.querySelector(`[data-field="${name}"]`)

function scrollTo(box, name, behavior = smooth()) {
  const field = name && find(box, name)
  if (!field || !box.clientHeight) return
  box.scrollTo({ top: field.getBoundingClientRect().top - box.getBoundingClientRect().top + box.scrollTop - box.clientHeight / 3, behavior })
}

/** Поле договору: значення або назва, якщо воно порожнє. Це span, а не button: довге значення має переноситися, як звичайний текст. */
function Field({ name, t, lang, info, value, error, active, locked, editing, onOpen }) {
  const title = info.title[lang]
  const state = `field ${value === undefined ? 'empty' : 'filled'}${active || editing ? ' active' : ''}${error && !editing ? ' wrong' : ''}${String(value).length < 4 ? ' short' : ''}`
  if (locked) return <span className={state}>{title}</span>
  const onKeyDown = (e) => {
    if (e.key !== 'Enter' && e.key !== ' ') return
    e.preventDefault()
    onOpen(name)
  }
  return (
    <>
      <span key={value} role="button" tabIndex={0} className={state} data-field={name} onClick={() => onOpen(name)} onKeyDown={onKeyDown}
        aria-label={`${title}: ${value ?? t.empty}, ${t.change}`}>{value ?? title}</span>
      {error && !editing && <span className="error" role="alert"> {error.message[lang]}</span>}
    </>
  )
}

/** Вікно під полем, на телефоні внизу екрана. Відкрите завжди лише одне. */
function Editor({ name, t, lang, info, value, error, place, onSave, onClose, onCancel }) {
  const [draft, setDraft] = useState(String(error?.value ?? value ?? ''))
  const [saving, setSaving] = useState(false)
  const [failed, setFailed] = useState(false)
  const form = useRef(null)
  const input = useRef(null)
  useEffect(() => { form.current.scrollIntoView({ block: 'nearest' }) }, []) // дужки потрібні: новий Chrome повертає звідси Promise

  async function submit(e) {
    e.preventDefault()
    if (!draft.trim() || saving) return
    setSaving(true)
    setFailed(false)
    const reply = await onSave({ [name]: draft }).catch(() => null)
    setSaving(false)
    setFailed(!reply)
    if (reply && !reply.errors.length) onClose()
    else input.current?.focus()
  }
  const problem = failed ? t.failed : error?.message[lang]
  return (
    <form ref={form} className="edit" style={{ '--x': `${place.x}px`, '--y': `${place.y}px` }} onSubmit={submit} onKeyDown={(e) => e.key === 'Escape' && onCancel()}>
      <label htmlFor="edit">{info.title[lang]}</label>
      <input ref={input} id="edit" lang="uk" autoFocus autoComplete="off" value={draft} onChange={(e) => setDraft(e.target.value)}
        aria-invalid={!!error} aria-describedby="edit-hint" maxLength={500} />
      <span id="edit-hint" className="hint">{problem ? <span className="error" role="alert">{problem}</span> : info.hint?.[lang]}</span>
      <span className="buttons">
        <button className="save" disabled={saving || !draft.trim()}>{saving ? t.saving : t.save}</button>
        <button type="button" onClick={onCancel}>{t.cancel}</button>
      </span>
    </form>
  )
}

export default function Contract({ t, lang, template, answers, errors, active, locked, visible, onSave, onCancel, after }) {
  const [editing, setEditing] = useState(null) // { name, place }
  const scroll = useRef(null)
  const target = active[0]
  const missing = Object.keys(template.fields).filter((f) => !(f in answers))
  const complete = !missing.length

  // Договір сам прокручується до полів, про які зараз питають, а заповнений показує з початку
  useEffect(() => { scrollTo(scroll.current, target) }, [target])
  useEffect(() => { scrollTo(scroll.current, target, 'auto') }, [visible]) // eslint-disable-line react-hooks/exhaustive-deps -- лише коли на телефоні відкрили договір
  useEffect(() => { if (complete) scroll.current.scrollTo({ top: 0, behavior: smooth() }) }, [complete])

  function open(name) {
    if (editing && editing.name !== name) onCancel(editing.name)
    const box = scroll.current.getBoundingClientRect()
    const field = [...find(scroll.current, name).getClientRects()].at(-1)
    setEditing({ name, place: { x: field.left - box.left, y: field.bottom - box.top + scroll.current.scrollTop + 6 } })
  }
  function close() {
    setEditing(null)
    setTimeout(() => find(scroll.current, editing.name)?.focus())
  }
  function openNext() {
    scrollTo(scroll.current, missing[0], 'auto')
    open(missing[0])
  }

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
                error={errors[part.field]} active={active.includes(part.field)} locked={locked} editing={editing?.name === part.field} onOpen={open} />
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
        {editing && (
          <Editor key={`${editing.name} ${answers[editing.name]}`} {...editing} t={t} lang={lang} info={template.fields[editing.name]}
            value={answers[editing.name]} error={errors[editing.name]} onSave={onSave} onClose={close} onCancel={() => { onCancel(editing.name); close() }} />
        )}
      </div>
      {!locked && <div className="after">{complete ? after : <button onClick={openNext}>{t.left(missing.length)}</button>}</div>}
    </section>
  )
}
