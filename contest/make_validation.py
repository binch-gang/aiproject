"""대회 약관 PDF → 파싱 → 마크다운 청킹 → 무작위 청크 30개 → 질문·답변 생성 → validation 데이터.

사용법: python contest/make_validation.py [policy.pdf 경로]
PDF가 없으면 대회 사이트에서 받는다. Anthropic API를 호출하고, 실패하면 claude -p(헤드리스)로 대체한다.
필요 패키지: pymupdf4llm langchain-text-splitters anthropic
"""

import csv
import json
import os
import pathlib
import random
import re
import subprocess
import sys
import tempfile
import urllib.request
from concurrent.futures import ThreadPoolExecutor

import pymupdf4llm
from langchain_text_splitters import RecursiveCharacterTextSplitter

MODEL = "claude-haiku-5-5"
HERE = pathlib.Path(__file__).parent
OUT = HERE / "validation"
URL = "https://rag-contest.asmr-cove.workers.dev/files/policy.pdf"
SIZE, OVERLAP, COUNT, SEED = 500, 100, 30, 42

SYSTEM = """너는 보험 약관 검색 시스템의 평가 질문을 만든다. 주어진 청크를 읽고 질문과 답변 한 쌍을 만든다.

# 규칙
- 가입자가 상담 창구에 묻듯 자연스러운 한국어로 묻는다. 약관 문장을 그대로 베끼지 말고 바꿔 말한다.
- 이 청크의 내용만으로 답할 수 있는 구체적인 질문이어야 한다. "이 조항", "위 내용" 같은 말은 쓰지 않는다.
- <위치>에 특약 이름이 있으면 질문에 그 특약 이름을 넣는다. 여러 특약에 같은 문장이 있기 때문이다.
- answer는 한두 문장, evidence는 근거 구절을 청크에서 글자 그대로 옮긴다(한 곳에서 이어진 부분만).
- 목차, 색인, 제목만 있는 청크처럼 물을 내용이 없으면 usable을 false로 하고 나머지는 빈 문자열로 둔다."""
SCHEMA = {"type": "object", "additionalProperties": False, "required": ["usable", "question", "answer", "evidence"],
          "properties": {"usable": {"type": "boolean"}, "question": {"type": "string"},
                         "answer": {"type": "string"}, "evidence": {"type": "string"}}}


def parse(pdf: pathlib.Path) -> list[str]:
    cache = OUT / "parsed_pages.json"
    if cache.exists():
        return json.loads(cache.read_text(encoding="utf-8"))
    if not pdf.exists():
        request = urllib.request.Request(URL, headers={"User-Agent": "rag-validation"})
        with urllib.request.urlopen(request) as r:
            pdf.write_bytes(r.read())
    pages = [p["text"] for p in pymupdf4llm.to_markdown(str(pdf), page_chunks=True, use_ocr=False, show_progress=False)]
    cache.write_text(json.dumps(pages, ensure_ascii=False), encoding="utf-8")
    return pages


RIDER = re.compile(r"(?:#{1,6}\s*)?([^.|#]{2,40}특약[ⅠⅡA-Z0-9]*)\s*\(무배당[^)]*\)")


def rider_of(pages: list[str], number: int) -> str | None:
    """쪽 머리글·표지의 특약 이름. PDF 제목 인식이 빠지는 특약이 있어 제목 계층만 믿지 않는다."""
    for n in (number, number - 1, number + 1):
        if 1 <= n <= len(pages):
            for line in pages[n - 1].splitlines():
                found = RIDER.fullmatch(line.strip().replace("*", "").strip("`"))
                if found:
                    return found[1].strip()
    return None


def chunk(pages: list[str]) -> list[dict]:
    """마크다운 제목에서 구역을 나누고, 긴 구역은 500자(100자 겹침)로 다시 나눈다."""
    sections, path, buffer, page_of = [], {}, [], []

    def flush():
        if buffer:
            sections.append((" > ".join(path[k] for k in sorted(path)), "\n".join(buffer), list(page_of)))
            buffer.clear()
            page_of.clear()

    for number, page in enumerate(pages, 1):
        for line in page.splitlines():
            if re.fullmatch(r"\s*(SHINHAN LIFE\s*)?\d*\s*", line) and line.strip():
                continue  # 쪽 바닥글
            heading = re.match(r"(#{1,6})\s+(.*)", line)
            if heading:
                flush()
                level = len(heading[1])
                path = {k: v for k, v in path.items() if k < level}
                path[level] = heading[2].replace("*", "").strip()
            buffer.append(line)
            page_of.append(number)
    flush()

    splitter = RecursiveCharacterTextSplitter(chunk_size=SIZE, chunk_overlap=OVERLAP, add_start_index=True)
    chunks = []
    for headings, text, numbers in sections:
        for doc in splitter.create_documents([text]):
            first = text[:doc.metadata["start_index"]].count("\n")
            last = first + doc.page_content.count("\n")
            rider = rider_of(pages, numbers[first])
            label = headings
            if rider:  # 머리글의 특약 이름을 맨 앞에 두고, 제목 경로에서는 조항 제목만 남긴다
                label = f"{rider} > {headings.split(' > ')[-1]}"
            chunks.append({"id": f"md{len(chunks):05d}", "headings": label, "text": doc.page_content,
                           "page_start": numbers[first], "page_end": numbers[min(last, len(numbers) - 1)]})
    return chunks


def eligible(c: dict) -> bool:
    text = c["text"]
    korean = len(re.findall(r"[가-힣]", text))
    return len(text) >= 200 and korean >= 100 and "····" not in text and "목 차" not in c["headings"]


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


squash = lambda s: re.sub(r"[\s*|#`\"'“”‘’-]|<br>", "", s)


def make(c: dict) -> dict | None:
    prompt = f"<위치>\n{c['headings']}\n</위치>\n\n<청크>\n{c['text']}\n</청크>"
    for _ in range(2):  # 근거가 청크에 없으면 한 번 다시 만든다
        try:
            data, via = generate(prompt)
        except Exception as e:
            print(f"생성 실패 {c['id']}: {type(e).__name__}", file=sys.stderr)
            continue
        if not data["usable"]:
            return None
        if data["evidence"] and squash(data["evidence"]) in squash(c["text"]):
            return {"question": data["question"], "answer": data["answer"], "evidence": data["evidence"],
                    "chunk_id": c["id"], "headings": c["headings"], "page_start": c["page_start"],
                    "page_end": c["page_end"], "chunk_text": c["text"], "generated_via": via}
    return None


def main():
    OUT.mkdir(exist_ok=True)
    pdf = pathlib.Path(sys.argv[1]) if len(sys.argv) > 1 else OUT / "policy.pdf"
    chunks = chunk(parse(pdf))
    (OUT / "chunks.json").write_text(json.dumps(chunks, ensure_ascii=False, indent=1), encoding="utf-8")
    pool = [c for c in chunks if eligible(c)]
    random.Random(SEED).shuffle(pool)
    print(f"청크 {len(chunks)}개, 질문 대상 {len(pool)}개, 최대 길이 {max(len(c['text']) for c in chunks)}자")

    rows, used = [], 0
    with ThreadPoolExecutor(5) as workers:
        while len(rows) < COUNT:
            batch = pool[used:used + COUNT - len(rows)]
            used += len(batch)
            rows += [r for r in workers.map(make, batch) if r]
    rows = [{"id": f"v{i:03d}", **r} for i, r in enumerate(rows, 1)]
    print(f"질문 {len(rows)}개 (뽑은 청크 {used}개, 제외 {used - len(rows)}개)")

    (OUT / "validation.json").write_text(json.dumps(rows, ensure_ascii=False, indent=1), encoding="utf-8")
    (OUT / "validation.jsonl").write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows), encoding="utf-8")
    with open(OUT / "validation.csv", "w", newline="", encoding="utf-8-sig") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


if __name__ == "__main__":
    main()
