// Той самий сервер з backend/, запущений у Pyodide: Python, зібраний для браузера
import templateUrl from '../../../backend/storage/templates/nadannya_poslug.docx?url'
import bridge from './bridge.py?raw'

const PYODIDE = 'https://cdn.jsdelivr.net/pyodide/v314.0.8/pyc/' // pyc: уже скомпільовані пакети, старт швидший
const sources = import.meta.glob('../../../backend/*.py', { query: '?raw', import: 'default', eager: true })

async function start() {
  const [{ loadPyodide }, template] = await Promise.all([
    import(/* @vite-ignore */ `${PYODIDE}pyodide.mjs`),
    fetch(templateUrl).then((r) => r.arrayBuffer()),
  ])
  const python = await loadPyodide({ indexURL: PYODIDE, packages: ['fastapi', 'sqlalchemy', 'lxml', 'micropip'] })
  await python.runPythonAsync("import micropip; await micropip.install(['python-docx==1.2.0', 'python-dotenv==1.2.4'])")
  python.FS.mkdirTree('/app/storage/templates')
  for (const [path, text] of Object.entries(sources)) python.FS.writeFile(`/app/${path.split('/').pop()}`, text)
  python.FS.writeFile('/app/storage/templates/nadannya_poslug.docx', new Uint8Array(template))
  python.FS.writeFile('/app/bridge.py', bridge)
  return python.runPythonAsync("import sys; sys.path.insert(0, '/app'); import bridge; await bridge.start(); bridge.call")
}

let server
onmessage = async ({ data: { id, method, path, body } }) => {
  try {
    server ??= start()
    const reply = await (await server)(method, path, body ?? '')
    const [status, bytes] = reply.toJs()
    reply.destroy()
    const content = new Uint8Array(bytes).buffer
    postMessage({ id, status, content }, [content])
  } catch (e) {
    server = undefined // наступний запит спробує запустити сервер ще раз
    postMessage({ id, error: String(e) })
  }
}
