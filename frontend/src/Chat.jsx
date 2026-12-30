import { useEffect, useRef, useState } from 'react'
import { IN_BROWSER } from './api'
import { nextGroup } from './flow'
import Icon from './Icon'

/** Перелік запитань на початку розмови: видно, що мати під рукою і що вже зроблено. */
function Plan({ t, lang, groups, answers }) {
  const next = nextGroup(groups, answers)
  return (
    <section className="plan">
      <h2>{t.plan}</h2>
      <ol>
        {groups.map((g, i) => {
          const done = g.fields.every((f) => f in answers)
          return <li key={g.id} className={done ? 'done' : g === next ? 'now' : ''}><i>{done ? <Icon name="check" /> : i + 1}</i>{g.title[lang]}{done && <span className="hidden">, {t.done}</span>}</li>
        })}
      </ol>
    </section>
  )
}

/** Тихий рядок-звіт: що записано в договір. Або просто текст, як після завантаження файлу. */
function Report({ t, lang, text }) {
  return (
    <div className="note">
      <Icon name="check" />
      <span>{Array.isArray(text) ? <>{t.added} {text.map((x, i) => <span key={i} className="item">{x.title[lang]} <b lang="uk">{x.value}</b></span>)}</> : text[lang]}</span>
    </div>
  )
}

export default function Chat({ t, lang, groups, answers, messages, busy, example, hint, onSend, onFillAll, after }) {
  const [text, setText] = useState('')
  const log = useRef(null)
  const input = useRef(null)
  const waitsForStart = IN_BROWSER && !messages.some((m) => m.role === 'note')

  useEffect(() => { log.current.scrollTop = log.current.scrollHeight }, [messages, busy])
  useEffect(() => { // коли відкрилася клавіатура, останнє повідомлення лишається на видноті
    const keep = new ResizeObserver(() => { if (log.current) log.current.scrollTop = log.current.scrollHeight })
    keep.observe(log.current)
    return () => keep.disconnect()
  }, [])
  useEffect(() => { if (!busy && matchMedia('(hover: hover)').matches) input.current?.focus() }, [busy]) // на телефоні не відкриваємо клавіатуру самі

  async function submit(e) {
    e.preventDefault()
    const answer = text.trim()
    if (!answer || busy) return
    setText('')
    if (!(await onSend(answer))) setText(answer)
  }
  const onKeyDown = (e) => { if (e.key === 'Enter' && !e.shiftKey && !e.nativeEvent.isComposing) submit(e) }

  return (
    <section className="chat" aria-label={t.chat}>
      <h1 className="hidden">Contract AI Builder</h1>
      <div className="log" role="log" ref={log} tabIndex={0} aria-label={t.chat}>
        {groups.length <= 10 && <Plan t={t} lang={lang} groups={groups} answers={answers} />}
        {messages.map((m, i) => m.role === 'note' ? <Report key={i} t={t} lang={lang} text={m.text} />
          : m.role === 'error' ? <div key={i} className="error"><Icon name="alert" /><p>{m.text[lang]}</p></div>
            : <p key={i} className={m.role} lang={m.role === 'user' ? 'uk' : undefined}>{m.text[lang] ?? m.text}</p>)}
        {busy && <div className="wait" role="status"><i /><span>{waitsForStart ? t.starting : t.saving}</span></div>}
        {!busy && after}
      </div>
      <div className="answer">
        {example && (
          <div className="chips">
            <button disabled={!!busy} onClick={() => onSend(example)}>{t.example}</button>
            {onFillAll && <button disabled={!!busy} title={t.fillAllHint} onClick={onFillAll}>{t.fillAll}</button>}
          </div>
        )}
        <form onSubmit={submit}>
          <textarea ref={input} rows={2} value={text} onChange={(e) => setText(e.target.value)} onKeyDown={onKeyDown}
            placeholder={hint || t.placeholder} aria-label={t.placeholder} maxLength={4000} autoComplete="off" enterKeyHint="send" />
          <button className="primary send" aria-label={t.send} title={t.send} disabled={!text.trim() || !!busy}><Icon name="up" /></button>
        </form>
      </div>
    </section>
  )
}
