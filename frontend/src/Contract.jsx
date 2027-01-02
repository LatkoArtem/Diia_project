import { useEffect, useRef, useState } from 'react'
import { depth, glue, pretty } from './flow'

const smooth = () => (matchMedia('(prefers-reduced-motion: reduce)').matches ? 'auto' : 'smooth')
const find = (box, name) => box.querySelector(`[data-field="${name}"]`)

/** Прокручує аркуш до поля. Якщо поле вже на видноті, аркуш не рухається. */
function reveal(box, name, behavior = smooth()) {
  const field = name && find(box, name)
  if (!field || !box.clientHeight) return
  const top = field.getBoundingClientRect().top - box.getBoundingClientRect().top
  if (top > box.clientHeight * 0.08 && top < box.clientHeight * 0.72) return
  box.scrollTo({ top: top + box.scrollTop - box.clientHeight / 3, behavior })
}

/** Поле договору: значення або назва, якщо воно порожнє. Це span, а не button: довге значення має переноситися, як звичайний текст. */
function Field({ name, left, right, t, lang, info, value, error, active, fresh, locked, editing, onOpen, onSeen }) {
  const title = info.title[lang]
  const text = pretty(value ?? title)
  const state = ['field', value === undefined ? 'empty' : 'filled', (active || editing) && 'active', error && !editing && 'wrong', fresh && 'fresh', text.length < 4 && 'short'].filter(Boolean).join(' ')
  const ink = <span key={text} className="ink" onAnimationEnd={onSeen}>{text}</span>
  const withSigns = (field) => left || right ? <span className="glue">{left}{field}{right}</span> : field
  if (locked) return withSigns(<span className={state}>{ink}</span>)
  const onKeyDown = (e) => {
    if (e.key !== 'Enter' && e.key !== ' ') return
    e.preventDefault()
    onOpen(name)
  }
  return (
    <>
      {withSigns(
        <span role="button" tabIndex={0} className={state} style={{ '--letters': text.length }} data-field={name} onClick={() => onOpen(name)} onKeyDown={onKeyDown}
          aria-label={`${title}: ${value === undefined ? t.empty : text}, ${t.change}`}>{ink}</span>
      )}
      {error && !editing && <span className="error" role="alert"> {pretty(error.message[lang])}</span>}
    </>
  )
}

/** Вікно під полем, на телефоні внизу екрана. Відкрите завжди лише одне. */
function Editor({ name, t, lang, info, value, error, offline, place, onSave, onClose, onCancel }) {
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
    const reply = await onSave({ [name]: draft }).catch((e) => console.error(e))
    setSaving(false)
    setFailed(!reply)
    if (reply && !reply.errors.length) onClose()
    else input.current?.focus()
  }
  const problem = pretty((failed ? offline : error?.message[lang]) ?? '')
  return (
    <form ref={form} className="edit" style={{ '--x': `${place.x}px`, '--y': `${place.y}px` }} onSubmit={submit} onKeyDown={(e) => e.key === 'Escape' && onCancel()}>
      <label htmlFor="edit">{info.title[lang]}</label>
      <input ref={input} id="edit" lang="uk" autoFocus autoComplete="off" value={draft} onChange={(e) => setDraft(e.target.value)}
        aria-invalid={!!error} aria-describedby="edit-hint" maxLength={500} />
      <span id="edit-hint" className="hint">{problem ? <span className="error" role="alert">{problem}</span> : info.hint?.[lang]}</span>
      <span className="buttons">
        <button className="primary save" disabled={saving || !draft.trim()}>{saving ? t.saving : t.save}</button>
        <button type="button" onClick={onCancel}>{t.cancel}</button>
      </span>
    </form>
  )
}

export default function Contract({ t, lang, template, answers, errors, active, fresh, locked, visible, offline, onSave, onSeen, onCancel, download }) {
  const [editing, setEditing] = useState(null) // { name, place }
  const scroll = useRef(null)
  const target = active[0]
  const fields = Object.keys(template.fields)
  const missing = fields.filter((f) => !(f in answers))
  const complete = !missing.length
  const shownFromTop = useRef(false)

  // Аркуш показує щойно записане поле, а за мить ті, про які зараз питають. Заповнений договір показує з початку
  useEffect(() => { if (!locked) reveal(scroll.current, fresh[0]) }, [fresh, locked])
  useEffect(() => {
    if (locked) return
    const show = () => {
      if (!complete) return reveal(scroll.current, target)
      scroll.current.scrollTo({ top: 0, behavior: smooth() })
      shownFromTop.current = scroll.current.clientHeight > 0
    }
    const timer = setTimeout(show, missing.length < fields.length ? 1600 : 0)
    return () => clearTimeout(timer)
  }, [target, complete, locked]) // eslint-disable-line react-hooks/exhaustive-deps -- лише коли змінилося запитання
  useEffect(() => { // на телефоні відкрили договір: заповнений уперше показуємо з початку, далі те, що змінилося
    if (locked) return
    if (!complete || shownFromTop.current) return reveal(scroll.current, fresh[0] ?? target, 'auto')
    scroll.current.scrollTop = 0
    shownFromTop.current = scroll.current.clientHeight > 0
  }, [visible]) // eslint-disable-line react-hooks/exhaustive-deps -- лише коли перемкнули вкладку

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
    reveal(scroll.current, missing[0], 'auto')
    open(missing[0])
  }

  const paragraph = (p, key) => {
    const isEmpty = (field) => answers[field] === undefined
    const parts = glue(p.parts.map((x) => typeof x === 'string' ? pretty(x) : x), isEmpty).map((part, i) => typeof part === 'string' ? part : (
      <Field key={i} name={part.field} left={part.left} right={part.right} t={t} lang={lang} info={template.fields[part.field]} value={answers[part.field]} error={errors[part.field]}
        active={active.includes(part.field)} fresh={fresh.includes(part.field)} locked={locked} editing={editing?.name === part.field} onOpen={open} onSeen={onSeen} />
    ))
    const blank = p.parts.some((part) => part.field && isEmpty(part.field)) // рядки з порожніми полями по ширині не тягнемо
    const kind = `p ${blank && p.align === 'justify' ? 'left' : p.align} ${p.bold ? 'bold' : ''}`
    const text = p.parts.every((part) => typeof part === 'string') ? p.parts.join('') : ''
    if (text.includes('\t')) return <div key={key} className={`${kind} columns`}>{text.split(/\t+/).map((c, i) => <span key={i}>{c}</span>)}</div> // табуляції ділять рядок підписів на дві сторони
    if (!p.number || p.align === 'center') return <div key={key} className={kind}>{p.number && `${p.number} `}{parts}</div>
    return <div key={key} className={`${kind} item d${depth(p.number)}`}><span>{p.number}</span><div>{parts}</div></div>
  }
  const cells = (row, key) => { // клітинки з кількома абзацами й полями (реквізити сторін) на телефоні стають одна під одну
    const sides = row.some((cell) => cell.length > 1 && cell.some((p) => p.parts.some((part) => part.field)))
    return <div key={key} className={`row ${sides ? 'sides' : ''}`}>{row.map((cell, i) => <div key={i}>{cell.map(paragraph)}</div>)}</div>
  }

  return (
    <section className="contract" aria-label={template.name[lang]}>
      {!locked && (
        <div className="bar">
          <div className="title">
            <strong title={template.name[lang]}>{template.name[lang]}</strong>
            <span className="tip">{t.clickHint}</span>
          </div>
          <span className="count">{t.progress(fields.length - missing.length, fields.length)}</span>
          {download('')}
          <progress value={fields.length - missing.length} max={fields.length} aria-label={t.progressLabel} />
        </div>
      )}
      <div className="scroll" ref={scroll} tabIndex={0} role="region" aria-label={template.name[lang]}>
        <article className="paper" lang="uk">
          {template.document.map((block, i) => block.cells ? cells(block.cells, i) : paragraph(block, i))}
        </article>
        {editing && (
          <Editor key={`${editing.name} ${answers[editing.name]}`} {...editing} t={t} lang={lang} info={template.fields[editing.name]}
            value={answers[editing.name]} error={errors[editing.name]} offline={offline} onSave={onSave} onClose={close} onCancel={() => { onCancel(editing.name); close() }} />
        )}
      </div>
      {!locked && <div className="after">{complete ? download('primary') : <button onClick={openNext}>{t.left(missing.length)}</button>}</div>}
    </section>
  )
}
