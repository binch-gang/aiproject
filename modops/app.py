"""금서고의 밤 신고 접수·검토 서비스."""

import hmac
import json
import os
import pathlib
import secrets
import time
from urllib.parse import unquote

from fastapi import FastAPI, Header, HTTPException, Request
from fastapi.responses import HTMLResponse, Response
from pydantic import BaseModel, Field

try:
    from . import core, llm, pipeline
    from .store import get_store
except ImportError:
    import core
    import llm
    import pipeline
    from store import get_store

HERE = pathlib.Path(__file__).resolve().parent
VERSION = "v7"
MAX_REPORTS = 300
app = FastAPI(title="금서고의 밤 신고 검토")


def asset(name: str) -> str:
    path = HERE / name
    if name == "game.html" and not path.exists():
        path = HERE / "game" / "index.html"
    return path.read_text(encoding="utf-8")


class Snapshot(BaseModel):
    cls: str = Field("", alias="class", max_length=10)
    level: int = Field(0, ge=0, le=99)
    hp: int = Field(0, ge=0, le=999)
    san: int = Field(0, ge=0, le=999)
    room: str = Field("", max_length=20)
    weapon: str = Field("", max_length=20)


class NewReport(BaseModel):
    text: str = Field(min_length=2, max_length=1000)
    game_id: str = Field("", pattern=r"^(GS-\d{4})?$")
    snapshot: Snapshot | None = None


class Status(BaseModel):
    status: str = Field(pattern=r"^(new|reviewing|done)$")


def setting(request: Request, name: str) -> str:
    env = request.scope.get("env")
    if env is not None:
        return str(getattr(env, name, "") or "")
    return os.environ.get(name, "")


def require_operator(request: Request, code: str):
    expected = setting(request, "ACCESS_CODE")
    if not expected:
        raise HTTPException(503, "접속 코드가 설정되지 않았습니다.")
    if not hmac.compare_digest(unquote(code).encode(), expected.encode()):
        raise HTTPException(401, "접속 코드가 틀립니다.")


@app.get("/", response_class=HTMLResponse)
async def page():
    return asset("page.html")


@app.get("/game", response_class=HTMLResponse)
async def game():
    return asset("game.html").replace("</body>", '<script src="/report.js"></script>\n</body>')


@app.get("/report.js")
async def report_js():
    return Response(asset("report.js"), media_type="text/javascript")


@app.get("/api/health")
async def health(request: Request):
    ready = bool(setting(request, "ACCESS_CODE") and setting(request, "MY_ANTHROPHIC_API_KEY"))
    return {"status": "ok", "analysis_enabled": ready}


@app.post("/api/reports", status_code=201)
async def submit(body: NewReport, request: Request):
    store = get_store(request)
    if len(await store.keys("report:")) >= MAX_REPORTS:
        raise HTTPException(429, "접수함이 가득 찼습니다.")
    now = time.time()
    rid = f"R{int(now * 1000)}{secrets.token_hex(2)}"
    report = {"id": rid, "created": now, "text": body.text.strip(), "game_id": body.game_id, "status": "new", "analysis": None}
    if body.game_id and body.snapshot:
        # 게임(브라우저)이 보낸 값이라 그 신고의 분석에만 쓰고, 더미 DB는 덮어쓰지 않는다.
        report["snapshot"] = {**body.snapshot.model_dump(by_alias=True), "events": ["신고 시점에 게임이 보낸 값 (서버 검증 전)"]}
    await store.put(f"report:{rid}", report)
    return {"id": rid}


@app.get("/api/reports")
async def reports(request: Request, x_access_code: str = Header("")):
    require_operator(request, x_access_code)
    store = get_store(request)
    items = [await store.get(k) for k in await store.keys("report:")]
    # 검토 순서: 처리 전 > 우선순위 > 증거 완성도 > 먼저 접수
    def order(r):
        a = r["analysis"]
        return (r["status"] == "done", a["priority"] if a else 9, -(a["completeness"] if a else 0), r["created"])
    return sorted((i for i in items if i), key=order)


@app.post("/api/reports/{rid}/analyze")
async def analyze(rid: str, request: Request, x_access_code: str = Header("")):
    require_operator(request, x_access_code)
    store = get_store(request)
    report = await store.get(f"report:{rid}")
    if not report:
        raise HTTPException(404, "없는 신고입니다.")
    text = f"[게임 ID: {report['game_id']}] {report['text']}" if report["game_id"] else report["text"]
    records = {}
    if report.get("snapshot") and report["game_id"] not in core.DATA["records"]:
        records[report["game_id"]] = report["snapshot"]
    try:
        report["analysis"] = await pipeline.run(text, VERSION, llm.LLM(setting(request, "MY_ANTHROPHIC_API_KEY")), records)
    except llm.LLMError as e:
        raise HTTPException(502, str(e)) from None
    await store.put(f"report:{rid}", report)
    return report


@app.post("/api/reports/{rid}/status")
async def set_status(rid: str, body: Status, request: Request, x_access_code: str = Header("")):
    require_operator(request, x_access_code)
    store = get_store(request)
    report = await store.get(f"report:{rid}")
    if not report:
        raise HTTPException(404, "없는 신고입니다.")
    report["status"] = body.status
    await store.put(f"report:{rid}", report)
    return report


@app.get("/api/catalog")
async def catalog():
    return {k: v["name"] for k, v in core.DATA["catalog"].items()}
