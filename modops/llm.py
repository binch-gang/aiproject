"""Claude Haiku 5.5 호출. 결과와 함께 시간·토큰·비용을 돌려준다.

- Worker: Anthropic API 직접 호출 (system 블록에 cache_control, 함수 호출은 tool use).
- 로컬: API를 호출하고, 실패하면 claude -p(헤드리스)로 대체한다. 헤드리스에는 사용자 정의 함수가 없어
  함수 호출을 '호출 계획 JSON → 코드 실행'으로 대신한다.
"""

import json
import os
import subprocess
import sys
import tempfile
import time

try:
    from .core import MODEL
except ImportError:
    from core import MODEL

IN_WORKER = sys.platform == "emscripten"
MAX_TOKENS = 4000
EFFORT = "medium"
PRICE = {"input": 0.10, "output": 0.50, "cache_read": 0.01, "cache_write": 0.125}  # USD / 100만 토큰


class LLMError(RuntimeError):
    pass


def _cost(usage: dict) -> float:
    return (usage.get("input_tokens", 0) * PRICE["input"] + usage.get("output_tokens", 0) * PRICE["output"]
            + (usage.get("cache_read_input_tokens") or 0) * PRICE["cache_read"]
            + (usage.get("cache_creation_input_tokens") or 0) * PRICE["cache_write"]) / 1_000_000


def _meta(path: str, started: float, usage: dict, cost: float | None = None) -> dict:
    return {"via": path, "seconds": round(time.time() - started, 2),
            "input_tokens": usage.get("input_tokens", 0), "output_tokens": usage.get("output_tokens", 0),
            "cache_read": usage.get("cache_read_input_tokens") or 0,
            "cache_write": usage.get("cache_creation_input_tokens") or 0,
            "cost_usd": _cost(usage) if cost is None else cost}


def _body(system: str, messages: list, **extra) -> dict:
    return {"model": MODEL, "max_tokens": MAX_TOKENS,
            "system": [{"type": "text", "text": system, "cache_control": {"type": "ephemeral"}}],
            "messages": messages, **extra}


class LLM:
    def __init__(self, api_key: str = ""):
        self.api_key = api_key
        self.cli_only = False  # API가 한 번 거절되면 이후에는 바로 헤드리스로 보낸다

    async def _post(self, body: dict) -> dict:
        if IN_WORKER:
            from workers import fetch

            response = await fetch("https://api.anthropic.com/v1/messages", method="POST",
                                   headers={"content-type": "application/json", "x-api-key": self.api_key,
                                            "anthropic-version": "2023-06-01"},
                                   body=json.dumps(body))
            if response.status != 200:
                raise LLMError(f"API 호출에 실패했습니다 ({response.status}).")
            return json.loads(await response.text())
        import anthropic

        key = os.environ.get("MY_ANTHROPHIC_API_KEY")
        if not key:
            raise RuntimeError("환경변수 MY_ANTHROPHIC_API_KEY가 없습니다.")
        return anthropic.Anthropic(api_key=key).messages.create(**body).model_dump()

    async def ask(self, system: str, prompt: str, schema: dict):
        started = time.time()
        if not self.cli_only:
            try:
                message = await self._post(_body(system, [{"role": "user", "content": prompt}], output_config={
                    "effort": EFFORT, "format": {"type": "json_schema", "schema": schema}}))
                if message.get("stop_reason") != "end_turn":
                    raise LLMError("응답이 중간에 끝났습니다.")
                text = "".join(b["text"] for b in message["content"] if b["type"] == "text")
                return json.loads(text), _meta("api", started, message["usage"])
            except Exception as e:
                self._fallback(e)
        return self._cli(system, prompt, schema)

    async def tools(self, system: str, prompt: str, tools: list, execute):
        """함수 호출. (실행한 호출 목록, 메타)를 돌려준다."""
        started = time.time()
        if not self.cli_only:
            try:
                messages, used, usage = [{"role": "user", "content": prompt}], [], {}
                for _ in range(4):
                    message = await self._post(_body(system, messages, tools=tools, output_config={"effort": EFFORT}))
                    for k, v in message["usage"].items():
                        if isinstance(v, int):
                            usage[k] = usage.get(k, 0) + v
                    if message.get("stop_reason") != "tool_use":
                        return used, _meta("api", started, usage)
                    results = []
                    for block in message["content"]:
                        if block["type"] == "tool_use":
                            result = execute(block["name"], block["input"])
                            used.append({"name": block["name"], "input": block["input"], "result": result})
                            results.append({"type": "tool_result", "tool_use_id": block["id"],
                                            "content": json.dumps(result, ensure_ascii=False)})
                    messages += [{"role": "assistant", "content": message["content"]},
                                 {"role": "user", "content": results}]
                return used, _meta("api", started, usage)
            except Exception as e:
                self._fallback(e)
        names = [t["name"] for t in tools]
        call = {"type": "object", "additionalProperties": False, "required": ["name", "argument"],
                "properties": {"name": {"type": "string", "enum": names}, "argument": {"type": "string"}}}
        schema = {"type": "object", "additionalProperties": False, "required": ["calls"],
                  "properties": {"calls": {"type": "array", "items": call}}}
        listing = "\n".join(f"- {t['name']}({next(iter(t['input_schema']['properties']))}): {t['description']}" for t in tools)
        plan, meta = self._cli(system, f"{prompt}\n\n# 사용할 수 있는 함수\n{listing}\n호출할 함수를 calls에 적는다.", schema)
        used = []
        for c in plan["calls"][:6]:
            tool = next(t for t in tools if t["name"] == c["name"])
            args = {next(iter(tool["input_schema"]["properties"])): c["argument"]}
            used.append({"name": c["name"], "input": args, "result": execute(c["name"], args)})
        return used, meta

    def _fallback(self, error: Exception):
        if IN_WORKER:
            print(f"LLM 호출 실패: {type(error).__name__}: {error}", file=sys.stderr)
            raise LLMError(str(error) if isinstance(error, LLMError) else "분석하지 못했습니다.") from None
        print(f"API 호출 실패, claude -p로 대체합니다: {type(error).__name__}: {error}", file=sys.stderr)
        self.cli_only = True

    def _cli(self, system: str, prompt: str, schema: dict):
        command = ["claude", "-p", "--model", MODEL, "--effort", EFFORT, "--safe-mode", "--tools", "",
                   "--no-session-persistence", "--system-prompt", system, "--output-format", "json",
                   "--json-schema", json.dumps(schema, ensure_ascii=False)]
        for attempt in (1, 2):
            started = time.time()
            with tempfile.TemporaryDirectory() as cwd:
                done = subprocess.run(command, input=prompt, capture_output=True, encoding="utf-8", cwd=cwd, timeout=180)
            result = json.loads(done.stdout) if done.returncode == 0 else {}
            if result.get("structured_output"):
                print("[claude -p]", file=sys.stderr)
                meta = _meta("claude -p", started, result.get("usage", {}), result.get("total_cost_usd"))
                meta["seconds"] = round(result.get("duration_api_ms", 0) / 1000, 2) or meta["seconds"]
                return result["structured_output"], meta
            print(f"claude -p 실패({attempt}): {(done.stderr or done.stdout)[-200:]}", file=sys.stderr)
        raise LLMError("분석하지 못했습니다.")
