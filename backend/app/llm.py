"""DeepSeek（OpenAI 兼容接口）客户端封装。"""
import json

from openai import OpenAI

from . import config

_client: OpenAI | None = None


def _get_client() -> OpenAI:
    global _client
    if _client is None:
        _client = OpenAI(api_key=config.DEEPSEEK_API_KEY, base_url=config.DEEPSEEK_BASE_URL)
    return _client


def chat(messages: list[dict], temperature: float = 0.3) -> str:
    resp = _get_client().chat.completions.create(
        model=config.DEEPSEEK_MODEL,
        messages=messages,
        temperature=temperature,
    )
    return resp.choices[0].message.content


def chat_stream(messages: list[dict], temperature: float = 0.3):
    """流式调用，逐段产出文本增量。"""
    stream = _get_client().chat.completions.create(
        model=config.DEEPSEEK_MODEL,
        messages=messages,
        temperature=temperature,
        stream=True,
    )
    for chunk in stream:
        if not chunk.choices:
            continue
        delta = chunk.choices[0].delta.content
        if delta:
            yield delta


def chat_json(messages: list[dict], temperature: float = 0.3) -> dict:
    """调用 LLM 并要求返回 JSON，做一定的容错解析。"""
    resp = _get_client().chat.completions.create(
        model=config.DEEPSEEK_MODEL,
        messages=messages,
        temperature=temperature,
        response_format={"type": "json_object"},
    )
    content = resp.choices[0].message.content
    try:
        return json.loads(content)
    except json.JSONDecodeError:
        # 兜底：尝试剥离 markdown 代码块
        if "```" in content:
            block = content.split("```")[1].strip()
            if block.startswith("json"):
                block = block[4:].strip()
            return json.loads(block)
        raise
