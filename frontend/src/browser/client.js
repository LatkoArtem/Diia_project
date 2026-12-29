// Запити до сервера, який працює у фоновому потоці цього ж браузера
const worker = new Worker(new URL('./worker.js', import.meta.url), { type: 'module' })
const waiting = new Map()
let last = 0

worker.onmessage = ({ data: { id, error, ...reply } }) => {
  const { resolve, reject } = waiting.get(id)
  waiting.delete(id)
  if (error) reject(new Error(error))
  else resolve(reply)
}

export const send = (method, path, body) =>
  new Promise((resolve, reject) => {
    waiting.set(++last, { resolve, reject })
    worker.postMessage({ id: last, method, path, body })
  })
