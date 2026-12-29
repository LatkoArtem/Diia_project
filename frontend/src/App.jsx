import { useEffect, useRef, useState } from 'react'
import * as api from './api'
import Chat from './Chat'
import Contract from './Contract'
import { REPLIES, TEXTS } from './texts'

const OFFLINE = Object.fromEntries(Object.entries(TEXTS).map(([lang, t]) => [lang, api.IN_BROWSER ? t.noPython : t.offline]))
const pause = (ms) => new Promise((done) => setTimeout(done, ms))

/** Приклад для полів групи, на які ще не відповіли. Адреси містять коми, тому їх ділить крапка з комою. */
function sample(group, given) {
  const answers = group?.example?.filter((_, i) => !(group.fields[i] in given)) ?? []
  return answers.join(answers.some((a) => a.includes(',')) ? '; ' : ', ')
}

const savedLang = () => localStorage.getItem('lang') || (navigator.language.startsWith('uk') ? 'uk' : 'en')

function download(content) {
  const link = document.createElement('a')
  link.href = URL.createObjectURL(new Blob([content]))
  link.download = 'contract.docx'
  link.click()
  setTimeout(() => URL.revokeObjectURL(link.href), 1000)
}

export default function App() {
  const [lang, setLang] = useState(savedLang)
  const [config, setConfig] = useState(null) // { demo, templates } або { failed: true }
  const [template, setTemplate] = useState(null)
  const [messages, setMessages] = useState([]) // порожньо: розмову ще не почато
  const [answers, setAnswers] = useState({})
  const [errors, setErrors] = useState({})
  const [busy, setBusy] = useState('')
  const [view, setView] = useState('chat') // лише для телефона
  const session = useRef(null)
  const latest = useRef({}) // останні відповіді для ланцюжка запитів, поки React не оновив стан

  const t = TEXTS[lang]
  const started = messages.length > 0
  const load = () => api.load().then((c) => { setConfig(c); setTemplate(c.templates[0]) }, () => setConfig({ failed: true }))
  useEffect(() => { load().then(api.warmUp) }, [])
  useEffect(() => {
    localStorage.setItem('lang', lang)
    document.documentElement.lang = lang
  }, [lang])

  const groups = template?.field_groups ?? []
  const nextGroup = (given) => groups.find((g) => g.fields.some((f) => !(f in given)))
  const add = (role, text) => setMessages((all) => [...all, { role, text }])
  const total = template ? Object.keys(template.fields).length : 0
  const done = Object.keys(answers).length
  const complete = total > 0 && done === total
  useEffect(() => { // відповіді живуть лише на цій сторінці
    if (!done) return
    const warn = (e) => e.preventDefault()
    window.addEventListener('beforeunload', warn)
    return () => window.removeEventListener('beforeunload', warn)
  }, [done])

  function openSession() {
    session.current ??= api.openSession(template.code).then((s) => s.session_id)
    session.current.catch(() => { session.current = null }) // наступна спроба відкриє нову
    return session.current
  }

  /** Записує значення і вирішує, що сказати далі. fromChat: чи відповідь прийшла з розмови. */
  async function save(fields, fromChat) {
    const before = nextGroup(latest.current)
    const reply = await api.saveAnswers(await openSession(), fields)
    latest.current = reply.current_answers
    setAnswers(reply.current_answers)
    setErrors((old) => ({
      ...Object.fromEntries(Object.entries(old).filter(([f]) => !(f in fields))),
      ...Object.fromEntries(reply.errors.map((e) => [e.field, e])),
    }))
    if (fromChat && reply.updated_fields.length) add('note', REPLIES.saved(reply.updated_fields, template.fields, reply.current_answers))
    if (fromChat && reply.errors.length) add('error', REPLIES.wrong(reply.errors, template.fields))

    const next = nextGroup(reply.current_answers)
    if (next !== before) add('bot', next ? next.prompt : REPLIES.done)
    else if (fromChat && next && !reply.errors.length) add('bot', REPLIES.missing(next.fields.filter((f) => !(f in reply.current_answers)), template.fields))
    return reply
  }

  /** Невдалу спробу скасовано: у договорі лишається попереднє значення, без помилки. */
  const forget = (field) => setErrors((old) => Object.fromEntries(Object.entries(old).filter(([f]) => f !== field)))

  async function getFile() {
    setBusy('file')
    try {
      download(await api.generate(await openSession()))
      add('bot', REPLIES.ready)
    } catch (e) {
      console.error(e)
      add('error', OFFLINE)
    }
    setBusy('')
  }

  /** Повертає false, якщо відповідь не дійшла: текст тоді лишається в полі вводу. */
  async function send(text) {
    const group = nextGroup(latest.current)
    setBusy('reply')
    add('user', text)
    try {
      const history = messages.filter((m) => m.role !== 'note').map((m) => ({ role: m.role, content: m.text[lang] ?? m.text }))
      const body = { session_id: await openSession(), user_message: text, chat_history: history }
      const reply = group ? await api.collect({ ...body, current_group_fields: group.fields }) : await api.review(body)
      if (reply.fields) await save(reply.fields, true)
      else if (reply.action === 'generate') return getFile()
      else add('bot', reply.message ?? group.prompt)
    } catch (e) {
      console.error(e)
      add('error', OFFLINE)
      setBusy('')
      return false
    }
    setBusy('')
    return true
  }

  async function fillAll() {
    for (let group; (group = nextGroup(latest.current)); await pause(600)) if (!(await send(sample(group, latest.current)))) return
  }

  function start() {
    add('bot', groups[0].prompt)
    openSession().catch(() => {}) // помилку покаже перша ж відповідь
    window.scrollTo(0, 0)
  }

  const active = nextGroup(answers)?.fields ?? []
  const downloadButton = (
    <button className="primary" disabled={!complete || !!busy} title={complete ? undefined : t.downloadHint} onClick={getFile}>{t.download}</button>
  )

  return (
    <div className={`app ${started ? 'work' : 'start'}`} data-view={view}>
      <header>
        <strong className="name">Contract AI Builder</strong>
        {started && (
          <div className="progress">
            <progress value={done} max={total} aria-label={t.progressLabel} />
            <span>{t.progress(done, total)}</span>
          </div>
        )}
        <button className="quiet lang" lang={lang === 'uk' ? 'en' : 'uk'} onClick={() => setLang(lang === 'uk' ? 'en' : 'uk')}>{t.other}</button>
        {started && <div className="download">{downloadButton}</div>}
        {started && (
          <nav aria-label="Contract AI Builder">
            <button aria-pressed={view === 'chat'} onClick={() => setView('chat')}>{t.chat}</button>
            <button aria-pressed={view === 'contract'} onClick={() => setView('contract')}>{t.contract} <span>{done}/{total}</span></button>
          </nav>
        )}
      </header>

      <main>
        {started ? (
          <Chat
            t={t} lang={lang} messages={messages} busy={busy} onSend={send}
            onFillAll={groups.every((g) => g.example) ? fillAll : null}
            example={sample(nextGroup(answers), answers)} after={complete && downloadButton}
          />
        ) : (
          <section className="intro">
            <h1>{t.headline}</h1>
            <p className="lead">{t.intro}</p>
            {config?.templates?.length > 1 && (
              <label>{t.template}
                <select value={template.code} onChange={(e) => setTemplate(config.templates.find((x) => x.code === e.target.value))}>
                  {config.templates.map((x) => <option key={x.code} value={x.code}>{x.name[lang]}</option>)}
                </select>
              </label>
            )}
            <button className="primary big" disabled={!template} onClick={start}>{t.start}</button>
          </section>
        )}
        {template ? (
          <Contract key={template.code} t={t} lang={lang} template={template} answers={answers} errors={errors}
            active={started ? active : []} locked={!started} visible={view} onSave={(fields) => save(fields, false)} onCancel={forget} after={downloadButton} />
        ) : (
          <section className="contract empty" role="status">
            {config ? <><p>{t.noTemplates}</p><button className="quiet" onClick={() => { setConfig(null); load() }}>{t.retry}</button></> : <p>{t.loading}</p>}
          </section>
        )}
        {!started && (
          <footer>
            {config && !config.failed && <p>{api.IN_BROWSER ? t.inBrowser : config.demo ? t.onServer : t.withModel}</p>}
            <p>{t.legal}</p>
            <a href="https://github.com/LatkoArtem/Diia_project">{t.code}</a>
          </footer>
        )}
      </main>
    </div>
  )
}
