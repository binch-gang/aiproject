"""Claude Haiku 5.5 호출.

- Cloudflare Worker: Anthropic API를 직접 호출한다(헤드리스 대체는 실행할 수 없다).
- 로컬: API를 호출하고, 실패하면 claude -p(헤드리스 모드)로 같은 요청을 보낸다.
"""

import json
import os
import subprocess
import sys
import tempfile

try:
    from .core import MODEL
except ImportError:
    from core import MODEL

IN_WORKER = sys.platform == "emscripten"
MAX_TOKENS = 4000


class LLMError(RuntimeError):
    pass


def _body(system: str, prompt: str, schema: dict) -> dict:
    return {
        "model": MODEL,
        "max_tokens": MAX_TOKENS,
        "system": system,
        "output_config": {"format": {"type": "json_schema", "schema": schema}},
        "messages": [{"role": "user", "content": prompt}],
    }


async def _from_worker(body: dict, api_key: str) -> dict:
    from workers import fetch

    response = await fetch(
        "https://api.anthropic.com/v1/messages",
        method="POST",
        headers={"content-type": "application/json", "x-api-key": api_key,
                 "anthropic-version": "2023-06-01"},
        body=json.dumps(body),
    )
    if response.status != 200:
        raise LLMError(f"API 호출에 실패했습니다 ({response.status}).")
    message = json.loads(await response.text())
    if message.get("stop_reason") != "end_turn":
        raise LLMError("응답이 중간에 끝났습니다. 다시 시도하세요.")
    return json.loads("".join(b["text"] for b in message["content"] if b["type"] == "text"))


def _from_api(body: dict) -> dict:
    import anthropic

    api_key = os.environ.get("MY_ANTHROPHIC_API_KEY")
    if not api_key:
        raise RuntimeError("환경변수 MY_ANTHROPHIC_API_KEY가 없습니다.")
    response = anthropic.Anthropic(api_key=api_key).messages.create(**body)
    if response.stop_reason != "end_turn":
        raise RuntimeError(f"stop_reason={response.stop_reason}")
    return json.loads("".join(b.text for b in response.content if b.type == "text"))


def _from_cli(system: str, prompt: str, schema: dict) -> dict:
    command = [
        "claude", "-p", "--model", MODEL, "--safe-mode",
        "--tools", "",  # 요청 본문이 도구를 실행시키지 못하게 모두 끈다
        "--no-session-persistence", "--system-prompt", system,
        "--output-format", "json", "--json-schema", json.dumps(schema, ensure_ascii=False),
    ]
    with tempfile.TemporaryDirectory() as cwd:
        done = subprocess.run(command, input=prompt, capture_output=True,
                              encoding="utf-8", cwd=cwd, timeout=180)
    if done.returncode != 0:
        raise RuntimeError(f"claude -p 종료 코드 {done.returncode}: {(done.stderr or done.stdout)[-300:]}")
    result = json.loads(done.stdout)
    if result.get("is_error") or not result.get("structured_output"):
        raise RuntimeError(f"claude -p 오류: {str(result.get('result'))[:300]}")
    return result["structured_output"]


def _local(system: str, prompt: str, schema: dict) -> tuple[dict, str]:
    try:
        data = _from_api(_body(system, prompt, schema))
        print("[Anthropic API]", file=sys.stderr)
        return data, "api"
    except Exception as e:
        print(f"API 호출 실패, claude -p로 대체합니다: {type(e).__name__}: {e}", file=sys.stderr)
        data = _from_cli(system, prompt, schema)
        print("[claude -p]", file=sys.stderr)
        return data, "claude -p"


async def call(system: str, prompt: str, schema: dict, api_key: str = "") -> tuple[dict, str]:
    try:
        if IN_WORKER:
            return await _from_worker(_body(system, prompt, schema), api_key), "api"
        from starlette.concurrency import run_in_threadpool

        return await run_in_threadpool(_local, system, prompt, schema)
    except LLMError:
        raise
    except Exception as e:  # 내부 오류 내용은 응답에 싣지 않는다
        print(f"LLM 호출 실패: {type(e).__name__}: {e}", file=sys.stderr)
        raise LLMError("분석하지 못했습니다. 다시 시도하세요.") from None
