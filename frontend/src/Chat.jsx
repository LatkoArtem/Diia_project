import { useEffect, useRef, useState } from 'react'
import { IN_BROWSER } from './api'

export default function Chat({ t, lang, messages, busy, example, onSend, onFillAll, after }) {
  const [text, setText] = useState('')
  const log = useRef(null)
  const input = useRef(null)
  const waitsForStart = IN_BROWSER && !messages.some((m) => m.role === 'note')

  useEffect(() => { log.current.scrollTop = log.current.scrollHeight }, [messages, busy])
  useEffect(() => { if (!busy && matchMedia('(hover: hover)').matches) input.current?.focus() }, [busy]) // на телефоні не відкриваємо клавіатуру самі

  async function submit(e) {
    e.preventDefault()
    const answer = text.trim()
    if (!answer || busy) return
    setText('')
    if (!(await onSend(answer))) setText(answer)
  }

  return (
    <section className="chat" aria-label={t.chat}>
      <h1 className="hidden">Contract AI Builder</h1>
      <div className="log" role="log" ref={log} tabIndex={0} aria-label={t.chat}>
        {messages.map((m, i) => (
          <p key={i} className={m.role} lang={m.role === 'user' ? 'uk' : undefined}>{m.text[lang] ?? m.text}</p>
        ))}
        {busy && <div className="note wait" role="status">{waitsForStart ? t.starting : t.saving}{waitsForStart && <i />}</div>}
        {!busy && after}
      </div>
      {example && (
        <div className="chips">
          <button disabled={!!busy} onClick={() => onSend(example)}>{t.example}</button>
          {onFillAll && <button disabled={!!busy} onClick={onFillAll}>{t.fillAll}</button>}
        </div>
      )}
      <form onSubmit={submit}>
        <input ref={input} value={text} onChange={(e) => setText(e.target.value)} placeholder={t.placeholder} aria-label={t.placeholder} maxLength={4000} autoComplete="off" />
        <button className="primary" disabled={!text.trim() || !!busy}>{t.send}</button>
      </form>
    </section>
  )
}
