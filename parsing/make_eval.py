"""재귀 분할 청크 10개를 골라 청크마다 질문 1개를 만들고 평가 데이터로 저장한다.

사용법: python parsing/make_eval.py
Anthropic API를 호출하고, 실패하면 claude -p(헤드리스)로 대체한다.
"""

import csv
import json
import os
import pathlib
import subprocess
import sys
import tempfile

MODEL = "claude-haiku-5-5"
HERE = pathlib.Path(__file__).parent
COUNT = 10
SYSTEM = """너는 검색 평가용 질문을 만드는 사람이다. 주어진 청크를 읽고 질문 1개를 만든다.

# 규칙
- 이 청크의 내용만으로 답할 수 있고, 소설의 다른 부분에는 답이 없을 만큼 구체적이어야 한다.
- 청크만 보고 쓴 티가 나지 않게, 독자가 검색창에 입력하듯 묻는다. "이 청크에서", "위 글에서" 같은 말은 쓰지 않는다.
- 청크의 문장을 그대로 베끼지 말고 바꿔 묻는다.
- 대명사(그, 그들) 대신 인물 이름을 쓴다. 청크에 이름이 없는 화자는 추측하지 않고 발언 내용으로 묻는다.
- 청크에 나온 사건과 발언의 순서를 바꿔 묻지 않는다.
- answer에는 정답을 한 문장으로, evidence에는 정답의 근거가 되는 구절을 청크에서 글자 그대로 옮긴다."""
SCHEMA = {"type": "object", "additionalProperties": False, "required": ["question", "answer", "evidence"],
          "properties": {k: {"type": "string"} for k in ("question", "answer", "evidence")}}


def select(chunks: list[dict]) -> list[dict]:
    """120자 이상인 청크 중에서 이야기 전체에 고르게 퍼지도록 고른다."""
    long = [c for c in chunks if c["length"] >= 120]
    return [long[round(i * (len(long) - 1) / (COUNT - 1))] for i in range(COUNT)]


def generate(prompt: str) -> tuple[dict, str]:
    try:
        import anthropic

        message = anthropic.Anthropic(api_key=os.environ["MY_ANTHROPHIC_API_KEY"]).messages.create(
            model=MODEL, max_tokens=4000, system=SYSTEM, messages=[{"role": "user", "content": prompt}],
            output_config={"effort": "medium", "format": {"type": "json_schema", "schema": SCHEMA}})
        print("[api]", file=sys.stderr)
        return json.loads("".join(b.text for b in message.content if b.type == "text")), "api"
    except Exception as e:
        print(f"API 호출 실패, claude -p로 대체합니다: {type(e).__name__}", file=sys.stderr)
    command = ["claude", "-p", "--model", MODEL, "--effort", "medium", "--safe-mode", "--tools", "",
               "--no-session-persistence", "--system-prompt", SYSTEM, "--output-format", "json",
               "--json-schema", json.dumps(SCHEMA, ensure_ascii=False)]
    with tempfile.TemporaryDirectory() as cwd:
        done = subprocess.run(command, input=prompt, capture_output=True, encoding="utf-8", cwd=cwd, timeout=180, check=True)
    print("[claude -p]", file=sys.stderr)
    return json.loads(done.stdout)["structured_output"], "claude -p"


def main():
    chunks = json.loads((HERE / "chunks" / "recursive.json").read_text(encoding="utf-8"))
    rows = []
    for n, chunk in enumerate(select(chunks), 1):
        data, via = generate(f"<청크>\n{chunk['text']}\n</청크>")
        rows.append({"id": f"q{n:02d}", "question": data["question"], "answer": data["answer"], "evidence": data["evidence"],
                     "evidence_in_chunk": data["evidence"].strip('"') in chunk["text"],
                     "chunk_id": f"recursive-{chunk['id']:03d}", "start": chunk["start"], "end": chunk["end"],
                     "chunk_text": chunk["text"], "generated_via": via})
    out = HERE / "eval"
    out.mkdir(exist_ok=True)
    (out / "questions.json").write_text(json.dumps(rows, ensure_ascii=False, indent=1), encoding="utf-8")
    with open(out / "questions.csv", "w", newline="", encoding="utf-8-sig") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


if __name__ == "__main__":
    main()
