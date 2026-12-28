"""문제 생성 호출.

- Cloudflare Worker: Anthropic API를 직접 호출한다(헤드리스 대체는 실행할 수 없다).
- 로컬: quiz.py를 그대로 써서, API가 실패하면 claude -p로 대체한다.
"""

import json
import sys

try:
    from .quizcore import MODEL, SCHEMA, SYSTEM, prepare
except ImportError:  # Worker에서는 최상위 모듈로 올라간다
    from quizcore import MODEL, SCHEMA, SYSTEM, prepare

IN_WORKER = sys.platform == "emscripten"


class GenerationError(RuntimeError):
    pass


async def _from_worker(prompt: str, count: int, api_key: str) -> list[dict]:
    from workers import fetch

    response = await fetch(
        "https://api.anthropic.com/v1/messages",
        method="POST",
        headers={
            "content-type": "application/json",
            "x-api-key": api_key,
            "anthropic-version": "2023-06-01",
        },
        body=json.dumps(
            {
                "model": MODEL,
                "max_tokens": 16000,
                "system": SYSTEM,
                "output_config": {"format": {"type": "json_schema", "schema": SCHEMA}},
                "messages": [{"role": "user", "content": prompt}],
            }
        ),
    )
    if response.status != 200:
        raise GenerationError(f"API 호출에 실패했습니다 ({response.status}).")
    message = json.loads(await response.text())
    if message.get("stop_reason") != "end_turn":
        raise GenerationError("문제 생성이 중간에 끝났습니다. 다시 시도하세요.")
    text = "".join(b["text"] for b in message["content"] if b["type"] == "text")
    return prepare(json.loads(text), count)


async def generate(prompt: str, count: int, api_key: str) -> list[dict]:
    try:
        if IN_WORKER:
            return await _from_worker(prompt, count, api_key)
        from starlette.concurrency import run_in_threadpool

        import quiz

        return await run_in_threadpool(quiz.generate, prompt, count)
    except GenerationError:
        raise
    except Exception as e:  # 내부 오류 내용은 응답에 싣지 않는다
        print(f"문제 생성 실패: {type(e).__name__}: {e}", file=sys.stderr)
        raise GenerationError("문제를 만들지 못했습니다. 다시 시도하세요.") from None
