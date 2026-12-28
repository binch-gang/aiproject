"""주제나 학습 자료로 시험 대비 4지선다 퀴즈를 만들고 채점한다.

Claude Haiku 5.5 API를 호출하고, 실패하면 claude -p(헤드리스 모드)로 대체한다.

사용법:
    python quiz.py "파이썬 기초 문법"          # 문제를 풀고 채점
    python quiz.py --file notes.txt -n 10      # 학습 자료에서 출제
    python quiz.py "한국사" --show             # 풀지 않고 문제와 정답만 출력
"""

import argparse
import json
import os
import subprocess
import sys
import tempfile

import anthropic

from quizapi.quizcore import MODEL, SCHEMA, SYSTEM, build_prompt, prepare

def generate_api(prompt: str) -> dict:
    api_key = os.environ.get("MY_ANTHROPHIC_API_KEY")
    if not api_key:
        raise RuntimeError("환경변수 MY_ANTHROPHIC_API_KEY가 없습니다.")
    response = anthropic.Anthropic(api_key=api_key).messages.create(
        model=MODEL,
        max_tokens=16000,
        system=SYSTEM,
        output_config={"format": {"type": "json_schema", "schema": SCHEMA}},
        messages=[{"role": "user", "content": prompt}],
    )
    if response.stop_reason != "end_turn":
        raise RuntimeError(f"생성하지 못했습니다 (stop_reason={response.stop_reason})")
    return json.loads("".join(b.text for b in response.content if b.type == "text"))


def generate_cli(prompt: str) -> dict:
    command = [
        "claude", "-p",
        "--model", MODEL,
        "--safe-mode",
        "--tools", "",  # 학습 자료 내용이 도구를 실행시키지 못하게 모두 끈다
        "--no-session-persistence",
        "--system-prompt", SYSTEM,
        "--output-format", "json",
        "--json-schema", json.dumps(SCHEMA, ensure_ascii=False),
    ]
    with tempfile.TemporaryDirectory() as cwd:
        done = subprocess.run(
            command, input=prompt, capture_output=True, encoding="utf-8", cwd=cwd, timeout=300
        )
    if done.returncode != 0:
        detail = (done.stderr or done.stdout).strip()[-500:]
        raise RuntimeError(f"claude -p 실패 (종료 코드 {done.returncode}): {detail}")
    result = json.loads(done.stdout)
    if result.get("is_error"):
        raise RuntimeError(f"claude -p 오류: {result.get('result')}")
    print(f"[claude -p 사용 모델: {', '.join(result.get('modelUsage', {}))}]", file=sys.stderr)
    return result.get("structured_output") or {}


def generate(prompt: str, count: int) -> list[dict]:
    try:
        questions = prepare(generate_api(prompt), count)
        print("[Anthropic API]", file=sys.stderr)
    except (anthropic.AnthropicError, RuntimeError, ValueError) as e:
        print(f"API 호출 실패, claude -p로 대체합니다: {e}", file=sys.stderr)
        questions = prepare(generate_cli(prompt), count)
    if len(questions) < count:
        print(f"주의: {count}문제 중 {len(questions)}문제만 생성됐습니다.", file=sys.stderr)
    return questions


def print_question(number: int, q: dict) -> None:
    print(f"\n{number}. {q['question']}")
    for i, choice in enumerate(q["choices"], 1):
        print(f"   {i}) {choice}")


def show(questions: list[dict]) -> None:
    for n, q in enumerate(questions, 1):
        print_question(n, q)
    print("\n--- 정답과 해설 ---")
    for n, q in enumerate(questions, 1):
        print(f"{n}. {q['answer_index'] + 1}) {q['explanation']}")


def take(questions: list[dict]) -> None:
    score = 0
    wrong = []
    for n, q in enumerate(questions, 1):
        print_question(n, q)
        reply = ""
        while reply not in ("1", "2", "3", "4"):
            reply = input("답(1-4)> ").strip()
        if int(reply) - 1 == q["answer_index"]:
            score += 1
            print("정답!")
        else:
            wrong.append(n)
            print(f"오답. 정답은 {q['answer_index'] + 1}번")
        print(f"해설: {q['explanation']}")
    print(f"\n점수: {score}/{len(questions)}")
    if wrong:
        print(f"다시 볼 문제: {', '.join(map(str, wrong))}번")


def main() -> None:
    parser = argparse.ArgumentParser(description="시험 대비 퀴즈 생성기")
    parser.add_argument("topic", nargs="?", help="출제 주제")
    parser.add_argument("--file", help="학습 자료 텍스트 파일(UTF-8)")
    parser.add_argument("-n", "--count", type=int, default=5, help="문제 수 (1~20, 기본 5)")
    parser.add_argument("--show", action="store_true", help="풀지 않고 문제와 정답 출력")
    args = parser.parse_args()
    if not 1 <= args.count <= 20:
        parser.error("문제 수는 1~20이어야 합니다.")
    if not args.topic and not args.file:
        parser.error("주제나 --file 중 하나는 필요합니다.")

    try:
        material = ""
        if args.file:
            with open(args.file, encoding="utf-8") as f:
                material = f.read().strip()
        prompt = build_prompt(args.count, args.topic or "", material)
        questions = generate(prompt, args.count)
        show(questions) if args.show else take(questions)
    except (OSError, subprocess.TimeoutExpired, RuntimeError, ValueError) as e:
        sys.exit(f"오류: {e}")
    except (EOFError, KeyboardInterrupt):
        sys.exit("\n중단했습니다.")


if __name__ == "__main__":
    main()
