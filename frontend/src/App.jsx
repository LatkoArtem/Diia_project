import { useEffect, useRef, useState } from 'react'
import * as api from './api'
import Chat from './Chat'
import Contract from './Contract'
import { nextGroup, preview, sample } from './flow'
import Icon from './Icon'
import { lower, REPLIES, TEXTS } from './texts'

const OFFLINE = Object.fromEntries(Object.entries(TEXTS).map(([lang, t]) => [lang, api.IN_BROWSER ? t.noPython : t.offline]))
const still = () => matchMedia('(prefers-reduced-motion: reduce)').matches
const pause = (ms) => new Promise((done) => setTimeout(done, ms))

const savedLang = () => localStorage.getItem('lang') || (navigator.language.startsWith('uk') ? 'uk' : 'en')

function download(content) {
  const link = document.createElement('a')
  link.href = URL.createObjectURL(new Blob([content]))
  link.download = 'contract.docx'
  link.click()
  setTimeout(() => URL.revokeObjectURL(link.href), 1000)
}

/** Напис змінюється, а ширина лишається: усі чотири лежать один на одному. Під час роботи кнопка не втрачає фокус, тому aria-disabled. */
function DownloadButton({ t, kind, state, ready, busy, onClick }) {
  const faces = { idle: ['down', t.download], making: ['down', t.making], made: ['check', t.made], failed: ['alert', t.retry] }
  return (
    <button className={`download ${kind}`} disabled={!ready} aria-disabled={busy || undefined} title={ready ? undefined : t.downloadHint} onClick={() => busy || onClick()}>
      {Object.entries(faces).map(([face, [icon, text]]) => <span key={face} className={face === state ? '' : 'ghost'}><Icon name={icon} />{text}</span>)}
    </button>
  )
}

export default function App() {
  const [config, setConfig] = useState(null) // { demo, templates } або { failed: true }
  const [round, setRound] = useState(0)
  const load = () => api.load().then(setConfig, () => setConfig({ failed: true }))
  useEffect(() => { load().then(api.warmUp) }, [])
  // Новий договір: новий key, тож зі сторінки зникає все, що стосувалося попереднього
  return <Page key={round} config={config} again={round > 0} onReload={() => { setConfig(null); load() }} onRestart={() => { window.scrollTo(0, 0); setRound(round + 1) }} />
}

function Page({ config, again, onReload, onRestart }) {
  const [lang, setLang] = useState(savedLang)
  const [chosen, setChosen] = useState('') // код шаблону, якщо їх кілька
  const [messages, setMessages] = useState([]) // порожньо: розмову ще не почато
  const [answers, setAnswers] = useState({})
  const [errors, setErrors] = useState({})
  const [fresh, setFresh] = useState([]) // щойно записані поля: у договорі вони спалахують
  const [shown, setShown] = useState(still() ? 3 : 0) // скільки вигаданих відповідей видно на старті
  const [busy, setBusy] = useState('') // reply, save або file
  const [file, setFile] = useState('idle') // що показує кнопка файлу: idle, making, made, failed
  const [downloaded, setDownloaded] = useState(false) // файл із цими відповідями вже в людини
  const [view, setView] = useState('chat') // лише для телефона
  const session = useRef(null)
  const latest = useRef({}) // останні відповіді для ланцюжка запитів, поки React не оновив стан
  const left = useRef(false) // почато новий договір: «Заповнити все» далі не йде
  const ask = useRef(null)

  const t = TEXTS[lang]
  const started = messages.length > 0
  const template = config?.templates?.find((x) => x.code === chosen) ?? config?.templates?.[0]
  useEffect(() => {
    left.current = false
    return () => { left.current = true }
  }, [])
  useEffect(() => {
    localStorage.setItem('lang', lang)
    document.documentElement.lang = lang
  }, [lang])

  const groups = template?.field_groups ?? []
  const add = (role, text) => setMessages((all) => [...all, { role, text }])
  const total = template ? Object.keys(template.fields).length : 0
  const done = Object.keys(answers).length
  const complete = total > 0 && done === total
  useEffect(() => { // на старті договір сам показує, як він заповнюється
    if (!template || started || shown >= 3) return
    const timer = setTimeout(() => setShown(shown + 1), shown ? 900 : 1400)
    return () => clearTimeout(timer)
  }, [template, started, shown])
  useEffect(() => { // відповіді живуть лише на цій сторінці
    if (!done || downloaded) return
    const warn = (e) => e.preventDefault()
    window.addEventListener('beforeunload', warn)
    return () => window.removeEventListener('beforeunload', warn)
  }, [done, downloaded])
  useEffect(() => {
    if (file !== 'made') return
    const timer = setTimeout(() => setFile('idle'), 2500)
    return () => clearTimeout(timer)
  }, [file])

  function openSession() {
    session.current ??= api.openSession(template.code).then((s) => s.session_id)
    session.current.catch(() => { session.current = null }) // наступна спроба відкриє нову
    return session.current
  }

  /** Записує значення і вирішує, що сказати далі. fromChat: чи відповідь прийшла з розмови. */
  async function save(fields, fromChat) {
    const before = latest.current
    const asked = nextGroup(groups, before)
    if (fromChat) setBusy('save')
    const reply = await api.saveAnswers(await openSession(), fields)
    latest.current = reply.current_answers
    setAnswers(reply.current_answers)
    setFresh(reply.updated_fields)
    if (reply.updated_fields.length) setDownloaded(false)
    setErrors((old) => ({
      ...Object.fromEntries(Object.entries(old).filter(([f]) => !(f in fields))),
      ...Object.fromEntries(reply.errors.map((e) => [e.field, e])),
    }))
    if (fromChat && reply.updated_fields.length) add('note', REPLIES.saved(reply.updated_fields, template.fields, reply.current_answers, before))
    if (fromChat && reply.errors.length) add('error', REPLIES.wrong(reply.errors, template.fields))

    const next = nextGroup(groups, reply.current_answers)
    if (next !== asked) add('bot', next ? next.prompt : REPLIES.done)
    else if (fromChat && next && !reply.errors.length) add('bot', REPLIES.missing(next.fields.filter((f) => !(f in reply.current_answers)), template.fields))
    return reply
  }

  /** Невдалу спробу скасовано: у договорі лишається попереднє значення, без помилки. */
  const forget = (field) => setErrors((old) => Object.fromEntries(Object.entries(old).filter(([f]) => f !== field)))

  async function getFile() {
    setBusy('file')
    setFile('making')
    const sent = latest.current // поки файл готувався, поле могли змінити
    try {
      download(await api.generate(await openSession()))
      add('note', REPLIES.ready)
      setFile('made')
      setDownloaded(latest.current === sent)
      return true
    } catch (e) {
      console.error(e)
      add('error', OFFLINE)
      setFile('failed')
      return false
    } finally {
      setBusy('')
    }
  }

  /** Повертає false, якщо відповідь не дійшла: текст тоді лишається в полі вводу. */
  async function send(text) {
    const group = nextGroup(groups, latest.current)
    setBusy('reply')
    add('user', text)
    try {
      const history = messages.filter((m) => m.role !== 'note').map((m) => ({ role: m.role, content: m.text[lang] ?? m.text }))
      const body = { session_id: await openSession(), user_message: text, chat_history: history }
      const reply = group ? await api.collect({ ...body, current_group_fields: group.fields }) : await api.review(body)
      if (reply.fields) await save(reply.fields, true)
      else if (reply.action === 'generate') return await getFile()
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
    for (let group; (group = nextGroup(groups, latest.current)); await pause(900)) if (left.current || !(await send(sample(group, latest.current)))) return
  }

  const restart = () => done && !downloaded ? ask.current.showModal() : onRestart()

  function start() {
    setFresh([])
    add('bot', groups[0].prompt)
    openSession().catch(() => {}) // помилку покаже перша ж відповідь
    window.scrollTo(0, 0)
  }

  const active = nextGroup(groups, answers)?.fields ?? []
  const example = sample(nextGroup(groups, answers), answers)
  const examples = preview(groups, shown)
  const downloadButton = (kind) => <DownloadButton t={t} kind={kind} state={file} ready={complete} busy={!!busy} onClick={getFile} />
  const logo = <><img src={`${import.meta.env.BASE_URL}favicon.svg`} alt="" width="22" height="22" />Contract AI Builder</>

  return (
    <div className={`app ${started ? 'work' : 'start'}`} data-view={view}>
      <header>
        {started ? <a className="name" href={import.meta.env.BASE_URL} title={t.restart} onClick={(e) => { e.preventDefault(); restart() }}>{logo}</a> : <strong className="name">{logo}</strong>}
        <button className="quiet lang" lang={lang === 'uk' ? 'en' : 'uk'} onClick={() => setLang(lang === 'uk' ? 'en' : 'uk')}>{t.other}</button>
        {started && (
          <nav aria-label="Contract AI Builder">
            <button aria-pressed={view === 'chat'} onClick={() => setView('chat')}>{t.chat}</button>
            <button aria-pressed={view === 'contract'} onClick={() => setView('contract')}>{t.contract} <span>{t.count(done, total)}</span></button>
          </nav>
        )}
      </header>

      <main>
        {started ? (
          <Chat
            t={t} lang={lang} groups={groups} answers={answers} messages={messages} busy={busy} onSend={send}
            onFillAll={groups.every((g) => g.example) ? fillAll : null}
            example={example} hint={complete ? ('city' in template.fields ? t.editExample : t.editOwn(lower(Object.values(template.fields)[0].title[lang]))) : example && t.forExample(example)}
            after={complete && (
              <div className="ready">
                <h2>{t.ready}</h2>
                <p>{t.file(total)}</p>
                {downloadButton('primary big')}
                <button className="quiet" onClick={restart}>{t.restart}</button>
              </div>
            )}
          />
        ) : (
          <section className="intro">
            <h1>{t.headline}</h1>
            <p className="lead">{t.intro}</p>
            {config?.templates?.length > 1 && (
              <label>{t.template}
                <select value={template.code} onChange={(e) => setChosen(e.target.value)}>
                  {config.templates.map((x) => <option key={x.code} value={x.code}>{x.name[lang]}</option>)}
                </select>
              </label>
            )}
            <div className="go">
              <button className="primary big" disabled={!template} autoFocus={again} onClick={start}>{t.start}</button>
              <p>
                {!(config?.templates?.length > 1) && <b>{template?.name[lang] ?? '\u00a0'}</b>}
                <span>{template ? t.size(groups.length, total) : '\u00a0'}</span>
              </p>
            </div>
          </section>
        )}
        {template ? (
          <Contract key={template.code} t={t} lang={lang} template={template} answers={started ? answers : examples} errors={errors}
            active={started ? active : []} fresh={started ? fresh : Object.keys(examples).slice(-1)} onSeen={() => setFresh([])} locked={!started} visible={view}
            offline={OFFLINE[lang]} onSave={(fields) => save(fields, false)} onCancel={forget} download={downloadButton} />
        ) : (
          <section className="contract empty" role="status">
            {config ? <><p>{t.noTemplates}</p><button onClick={onReload}>{t.retry}</button></> : <p>{t.loading}</p>}
          </section>
        )}
        {!started && (
          <footer>
            {(api.IN_BROWSER || (config && !config.failed)) && <p>{api.IN_BROWSER ? t.inBrowser : config.demo ? t.onServer : t.withModel}</p>}
            <p>{t.legal} <a href="https://github.com/LatkoArtem/Diia_project">{t.code}</a></p>
          </footer>
        )}
      </main>
      <dialog ref={ask} aria-labelledby="ask">
        <h2 id="ask">{t.restartAsk}</h2>
        <p>{t.restartNote}</p>
        <div className="buttons">
          <button onClick={() => ask.current.close()}>{t.restartNo}</button>
          <button className="primary" onClick={onRestart}>{t.restartYes}</button>
        </div>
      </dialog>
    </div>
  )
}
