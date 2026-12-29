"""웹 서비스의 문제 은행(quizapi/quizzes.json)을 만든다.

주제마다 여러 번 출제하고, 정답을 가린 채 다시 풀게 해서 답이 다르거나 모호한 문제는 버린다.
API가 실패하면 quiz.py와 같이 claude -p로 대체한다.

사용법: python quizapi/build_bank.py
"""

import json
import os
import pathlib
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))

import anthropic  # noqa: E402

import quiz  # noqa: E402
from quizapi.quizcore import MODEL, build_prompt  # noqa: E402

TOPICS = [
    ("파이썬 기초 문법", "🐍"),
    ("한국사 상식", "🏯"),
    ("생명과학: 세포와 광합성", "🌿"),
    ("영어 어휘와 문법 (중급)", "🔤"),
    ("컴퓨터 일반: 네트워크와 운영체제", "💻"),
    ("SQL과 데이터베이스 기초", "🗄️"),
]
BATCHES, PER_BATCH = 3, 12
CHECK_SYSTEM = """당신은 4지선다 문제를 검토합니다. 각 문제를 직접 풀어 answer_index(0~3)를 고르세요.
정답이 없거나 둘 이상이거나, 문제 문장이나 코드에 오류가 있으면 flawed를 true로 하세요."""
CHECK_SCHEMA = {
    "type": "object",
    "properties": {
        "answers": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "number": {"type": "integer"},
                    "answer_index": {"type": "integer", "enum": [0, 1, 2, 3]},
                    "flawed": {"type": "boolean"},
                },
                "required": ["number", "answer_index", "flawed"],
                "additionalProperties": False,
            },
        }
    },
    "required": ["answers"],
    "additionalProperties": False,
}


def ask(system: str, prompt: str, schema: dict) -> dict:
    try:
        response = anthropic.Anthropic(api_key=os.environ["MY_ANTHROPHIC_API_KEY"]).messages.create(
            model=MODEL,
            max_tokens=16000,
            system=system,
            output_config={"format": {"type": "json_schema", "schema": schema}},
            messages=[{"role": "user", "content": prompt}],
        )
        return json.loads("".join(b.text for b in response.content if b.type == "text"))
    except (anthropic.AnthropicError, KeyError, ValueError) as e:
        print(f"API 호출 실패, claude -p로 대체합니다: {type(e).__name__}", file=sys.stderr)
    command = [
        "claude", "-p", "--model", MODEL, "--safe-mode", "--tools", "", "--no-session-persistence",
        "--system-prompt", system, "--output-format", "json",
        "--json-schema", json.dumps(schema),
    ]
    with tempfile.TemporaryDirectory() as cwd:
        done = subprocess.run(command, input=prompt, capture_output=True, encoding="utf-8",
                              cwd=cwd, timeout=600, check=True)
    return json.loads(done.stdout).get("structured_output") or {}


def verify(questions: list[dict]) -> list[dict]:
    listed = "\n\n".join(
        f"[{n}] {q['question']}\n" + "\n".join(f"{i}) {c}" for i, c in enumerate(q["choices"]))
        for n, q in enumerate(questions)
    )
    checked = {a["number"]: a for a in ask(CHECK_SYSTEM, listed, CHECK_SCHEMA).get("answers", [])}
    return [
        q for n, q in enumerate(questions)
        if n in checked and not checked[n]["flawed"] and checked[n]["answer_index"] == q["answer_index"]
    ]


def build(topic_icon: tuple[str, str]) -> dict:
    topic, icon = topic_icon
    kept, seen = [], []
    for _ in range(BATCHES):
        try:
            batch = quiz.generate(build_prompt(PER_BATCH, topic, avoid=seen), PER_BATCH)
            new = [q for q in batch if q["question"] not in seen]
            seen += [q["question"] for q in new]
            passed = verify(new)
        except (RuntimeError, ValueError, subprocess.SubprocessError) as e:
            print(f"{topic}: 한 묶음 실패 ({type(e).__name__})", file=sys.stderr)
            continue
        print(f"{topic}: {len(new)}문제 중 {len(passed)}문제 통과", flush=True)
        kept += passed
    return {"topic": topic, "icon": icon, "questions": kept}


def main() -> None:
    with ThreadPoolExecutor(max_workers=3) as pool:
        sets = list(pool.map(build, TOPICS))
    if any(len(s["questions"]) < 10 for s in sets):
        sys.exit("문제가 부족한 주제가 있어 저장하지 않습니다.")
    (HERE / "quizzes.json").write_text(json.dumps(sets, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print("저장:", ", ".join(f"{s['topic']} {len(s['questions'])}" for s in sets))


if __name__ == "__main__":
    main()
