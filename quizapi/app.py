"""시험 대비 퀴즈 웹 서비스 (FastAPI). API와 화면을 함께 제공한다.

로컬 실행: ACCESS_CODE=원하는코드 uvicorn quizapi.app:app
API 문서:  /docs
"""

import hashlib
import json
import os
import random
import secrets
from pathlib import Path

from fastapi import FastAPI, Header, HTTPException, Request
from fastapi.responses import HTMLResponse
from pydantic import BaseModel, Field

try:
    from . import llm
    from .quizcore import build_prompt
except ImportError:  # Worker에서는 최상위 모듈로 올라간다
    import llm
    from quizcore import build_prompt

HERE = Path(__file__).resolve().parent
BANK_PATH = HERE / "quizzes.json"  # quizapi/build_bank.py로 만든다

app = FastAPI(title="시험 대비 퀴즈 API", version="1.0.0")


class Question(BaseModel):
    id: str
    question: str
    choices: list[str]
    answer_index: int
    explanation: str


class QuizSummary(BaseModel):
    id: int
    topic: str
    icon: str
    count: int


class Quiz(BaseModel):
    topic: str
    questions: list[Question]


class Draw(Quiz):
    total: int
    unseen_left: int  # 이번 출제 뒤에 남은, 아직 안 푼 문제 수
    reset: bool  # 안 푼 문제가 모자라 이미 푼 문제를 다시 섞었는지


class DrawRequest(BaseModel):
    count: int = Field(5, ge=1, le=20)
    seen: list[str] = Field(default_factory=list, max_length=1000)


class GenerateRequest(BaseModel):
    topic: str = Field("", max_length=200)
    material: str = Field("", max_length=8000)
    count: int = Field(5, ge=1, le=10)
    avoid: list[str] = Field(default_factory=list, max_length=40)  # 겹치지 않게 할 기존 문제


def question_id(q: dict) -> str:
    return hashlib.sha256(q["question"].encode()).hexdigest()[:12]


def with_ids(questions: list[dict]) -> list[dict]:
    return [{**q, "id": question_id(q)} for q in questions]


def bank() -> list[dict]:
    sets = json.loads(BANK_PATH.read_text(encoding="utf-8"))
    return [{**s, "questions": with_ids(s["questions"])} for s in sets]


def find(quiz_id: int) -> dict:
    sets = bank()
    if not 0 <= quiz_id < len(sets):
        raise HTTPException(404, "문제집이 없습니다.")
    return sets[quiz_id]


def setting(request: Request, name: str) -> str:
    """Worker에서는 바인딩(env)에서, 로컬에서는 환경변수에서 읽는다."""
    env = request.scope.get("env")
    value = getattr(env, name, None) if env is not None else os.environ.get(name)
    return str(value) if value else ""


@app.get("/", response_class=HTMLResponse, include_in_schema=False)
async def page() -> str:
    return (HERE / "page.html").read_text(encoding="utf-8")


@app.get("/api/health")
async def health(request: Request) -> dict:
    enabled = bool(setting(request, "ACCESS_CODE"))
    if llm.IN_WORKER:
        enabled = enabled and bool(setting(request, "MY_ANTHROPHIC_API_KEY"))
    return {"status": "ok", "generation_enabled": enabled}


@app.get("/api/quizzes", response_model=list[QuizSummary])
async def list_quizzes():
    return [
        {"id": i, "topic": s["topic"], "icon": s.get("icon", "📘"), "count": len(s["questions"])}
        for i, s in enumerate(bank())
    ]


@app.get("/api/quizzes/{quiz_id}", response_model=Quiz)
async def get_quiz(quiz_id: int):
    return find(quiz_id)


@app.post("/api/quizzes/{quiz_id}/draw", response_model=Draw)
async def draw(quiz_id: int, body: DrawRequest):
    """안 푼 문제를 먼저 무작위로 뽑는다. 모자라면 푼 문제를 섞어 채운다."""
    quiz_set = find(quiz_id)
    questions, seen = quiz_set["questions"], set(body.seen)
    fresh = [q for q in questions if q["id"] not in seen]
    old = [q for q in questions if q["id"] in seen]
    count = min(body.count, len(questions))
    picked = random.sample(fresh, min(count, len(fresh)))
    reset = len(picked) < count
    if reset:
        picked += random.sample(old, count - len(picked))
    return {
        "topic": quiz_set["topic"],
        "questions": picked,
        "total": len(questions),
        "unseen_left": max(len(fresh) - count, 0),
        "reset": reset,
    }


@app.post("/api/quizzes/generate", response_model=Quiz)
async def generate_quiz(body: GenerateRequest, request: Request, x_access_code: str = Header("")):
    expected = setting(request, "ACCESS_CODE")
    api_key = setting(request, "MY_ANTHROPHIC_API_KEY")
    if not expected or (llm.IN_WORKER and not api_key):
        raise HTTPException(503, "실시간 출제가 설정되지 않았습니다.")
    if not secrets.compare_digest(x_access_code.encode(), expected.encode()):
        raise HTTPException(401, "접속 코드가 틀립니다.")
    topic, material = body.topic.strip(), body.material.strip()
    if not topic and not material:
        raise HTTPException(400, "주제나 학습 자료를 입력하세요.")
    try:
        avoid = [q[:300] for q in body.avoid]
        prompt = build_prompt(body.count, topic, material, avoid)
        questions = await llm.generate(prompt, body.count, api_key)
    except llm.GenerationError as e:
        raise HTTPException(502, str(e)) from None
    return {"topic": topic or "학습 자료", "questions": with_ids(questions)}
