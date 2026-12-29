// Звідки відповідає сервер: з адреси VITE_API_URL або, у збірці `--mode pages`, з цього ж браузера
export const IN_BROWSER = import.meta.env.MODE === 'pages'
const API = import.meta.env.VITE_API_URL || 'http://127.0.0.1:8000'

async function overNetwork(method, path, body) {
  const reply = await fetch(API + path, { method, headers: body && { 'Content-Type': 'application/json' }, body })
  return { status: reply.status, content: await reply.arrayBuffer() }
}

async function request(method, path, body) {
  const send = IN_BROWSER ? (await import('./browser/client.js')).send : overNetwork
  const { status, content } = await send(method, path, body && JSON.stringify(body))
  if (status !== 200) throw new Error(`${method} ${path}: ${status}`)
  return content
}
const json = async (...args) => JSON.parse(new TextDecoder().decode(await request(...args)))

/** Сервер у браузері завантажується довго, тому починаємо, щойно сторінка намалювалася. */
export function warmUp() {
  if (!IN_BROWSER || navigator.connection?.saveData) return
  const later = window.requestIdleCallback ?? ((run) => setTimeout(run, 200))
  setTimeout(() => later(() => request('GET', '/config').catch(() => {})), 1500)
}

export async function load() {
  if (IN_BROWSER) {
    const [template] = Object.values(import.meta.glob('./browser/templates.json', { import: 'default' })) // файл створює backend/export_templates.py
    return { demo: true, templates: await template() }
  }
  const [{ demo }, templates] = await Promise.all([json('GET', '/config'), json('GET', '/templates')])
  return { demo, templates }
}
export const openSession = (code) => json('POST', `/start_session?template_code=${encodeURIComponent(code)}`)
export const collect = (body) => json('POST', '/assistant/conversational_collect', body)
export const review = (body) => json('POST', '/assistant/review_mode', body)
export const saveAnswers = (session, fields) => json('POST', `/session/${session}/answer`, fields)
export const generate = (session) => request('POST', `/session/${session}/generate`)
