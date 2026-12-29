"""Єдине місце, де застосунок звертається до мовної моделі. Підходить будь-який OpenAI-сумісний постачальник."""
import json
import os

def is_configured() -> bool:
    return bool(os.getenv("LLM_API_KEY"))

def ask(messages: list[dict], temperature: float, **options) -> str:
    import openai  # демо-режиму ця бібліотека не потрібна

    client = openai.OpenAI(
        api_key=os.environ["LLM_API_KEY"],
        base_url=os.getenv("LLM_BASE_URL") or None,  # None: адреса OpenAI
        timeout=60,
    )
    options |= {"model": os.getenv("LLM_MODEL") or "gpt-5-mini", "messages": messages}
    try:
        reply = client.chat.completions.create(temperature=temperature, **options)
    except openai.BadRequestError:
        # Деякі моделі приймають лише стандартну температуру
        reply = client.chat.completions.create(**options)
    return reply.choices[0].message.content or ""

def ask_json(messages: list[dict], temperature: float) -> dict:
    data = json.loads(ask(messages, temperature, response_format={"type": "json_object"}))
    if not isinstance(data, dict):
        raise ValueError("Модель повернула не об'єкт JSON")
    return data
