"""Запити зі сторінки йдуть у застосунок FastAPI напряму, без мережі. Код сервера той самий."""
import anyio.to_thread
import httpx


async def _here(func, *args, **_):  # у браузері немає потоків, тому функції виконуються на місці
    return func(*args)

anyio.to_thread.run_sync = _here

import main  # noqa: E402

_client = httpx.AsyncClient(transport=httpx.ASGITransport(app=main.app), base_url="http://browser")
_lifespan = main.lifespan(main.app)


async def start():
    await _lifespan.__aenter__()


async def call(method, path, body):
    reply = await _client.request(method, path, content=body, headers={"Content-Type": "application/json"})
    return reply.status_code, reply.content
