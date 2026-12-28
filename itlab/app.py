"""IT 요청 구조화 프롬프트 실습 API."""

import hmac
import json
import os
import pathlib
from urllib.parse import unquote

from fastapi import FastAPI, Header, HTTPException, Request
from fastapi.responses import HTMLResponse
from pydantic import BaseModel, Field

try:
    from . import core, llm, pipeline
except ImportError:
    import core
    import llm
    import pipeline

HERE = pathlib.Path(__file__).resolve().parent
CASES = json.loads((HERE / "cases.json").read_text(encoding="utf-8"))
BY_ID = {c["id"]: c for c in CASES}

app = FastAPI(title="IT 요청 구조화 프롬프트 실습")


class AnalyzeRequest(BaseModel):
    text: str = Field("", max_length=2000)
    case_id: str = ""
    techniques: list[str] = Field(default_factory=list, max_length=6)


def setting(request: Request, name: str) -> str:
    env = request.scope.get("env")  # Worker 비밀값
    if env is not None:
        return str(getattr(env, name, "") or "")
    return os.environ.get(name, "")


@app.get("/", response_class=HTMLResponse)
async def page():
    return (HERE / "page.html").read_text(encoding="utf-8")


@app.get("/api/health")
async def health(request: Request):
    ready = bool(setting(request, "ACCESS_CODE") and setting(request, "MY_ANTHROPHIC_API_KEY"))
    return {"status": "ok", "analysis_enabled": ready}


@app.get("/api/techniques")
async def techniques():
    return [{"id": key, **value} for key, value in core.TECHNIQUES.items()]


@app.get("/api/cases")
async def cases():
    return CASES


@app.post("/api/analyze")
async def analyze(body: AnalyzeRequest, request: Request, x_access_code: str = Header("")):
    code = setting(request, "ACCESS_CODE")
    if not code:
        raise HTTPException(503, "접속 코드가 설정되지 않아 분석이 꺼져 있습니다.")
    if not hmac.compare_digest(unquote(x_access_code).encode(), code.encode()):
        raise HTTPException(401, "접속 코드가 틀립니다.")

    case = None
    if body.case_id:
        case = BY_ID.get(body.case_id)
        if not case:
            raise HTTPException(404, "없는 사례입니다.")
    text = case["text"] if case else body.text.strip()
    if not text:
        raise HTTPException(422, "분석할 요청을 입력하세요.")
    try:
        selected = core.clean_techniques(body.techniques)
    except ValueError as e:
        raise HTTPException(422, str(e)) from None

    key = setting(request, "MY_ANTHROPHIC_API_KEY")

    async def call(system, prompt, schema):
        return await llm.call(system, prompt, schema, key)

    try:
        output = await pipeline.run(text, selected, call)
    except llm.LLMError as e:
        raise HTTPException(502, str(e)) from None
    output["grade"] = core.grade(case["gold"], output["result"]) if case else None
    return output
