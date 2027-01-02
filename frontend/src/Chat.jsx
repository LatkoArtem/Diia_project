import { useEffect, useLayoutEffect, useRef, useState } from 'react'
import { IN_BROWSER } from './api'
import { nextGroup, pretty } from './flow'
import Icon from './Icon'
import { lower } from './texts'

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

/** Тихий рядок-звіт: що записано в договір або змінено. Або просто текст, як після завантаження файлу. */
function Report({ t, lang, text }) {
  if (!Array.isArray(text)) return <div className="note"><Icon name="check" /><span>{text[lang]}</span></div>
  return ['added', 'changed', 'same'].filter((kind) => text.some((x) => x.kind === kind)).map((kind) => (
    <div key={kind} className="note">
      <Icon name="check" />
      <span>
        {t[kind]} {text.filter((x) => x.kind === kind).map((x, i) => (
          <span key={i} className="item">
            {lower(x.title[lang])}{kind === 'changed' && <>, {t.was} <span lang="uk">{pretty(x.old)}</span>, {t.now}</>} <b lang="uk">{pretty(x.value)}</b>
          </span>
        ))}
      </span>
    </div>
  ))
}

export default function Chat({ t, lang, groups, answers, messages, busy, example, hint, onSend, onFillAll, after }) {
  const [text, setText] = useState('')
  const log = useRef(null)
  const input = useRef(null)
  const waiting = !!busy && busy !== 'file' // файл готує сама кнопка, розмова стоїть на місці
  const waitsForStart = IN_BROWSER && !messages.some((m) => m.role === 'note')

  useLayoutEffect(() => { log.current.scrollTop = log.current.scrollHeight }, [messages, busy]) // до малювання: інакше картка з кнопкою на мить зсувається
  useEffect(() => { // коли відкрилася клавіатура, останнє повідомлення лишається на видноті
    const keep = new ResizeObserver(() => { if (log.current) log.current.scrollTop = log.current.scrollHeight })
    keep.observe(log.current)
    return () => keep.disconnect()
  }, [])
  useEffect(() => { if (!waiting && matchMedia('(hover: hover)').matches) input.current?.focus() }, [waiting]) // на телефоні не відкриваємо клавіатуру самі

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
          : m.role === 'error' ? <div key={i} className="error"><Icon name="alert" /><div>{pretty(m.text[lang]).split('\n').map((line) => <p key={line}>{line}</p>)}</div></div>
            : <p key={i} className={m.role} lang={m.role === 'user' ? 'uk' : undefined}>{pretty(m.text[lang] ?? m.text)}</p>)}
        {waiting && <div className="wait" role="status"><i /><span>{waitsForStart ? t.starting : busy === 'save' ? t.saving : t.reading}</span></div>}
        {after}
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
