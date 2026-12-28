"""검색·답변 페이지를 로컬에서 실행한다: python parsing/serve.py → http://127.0.0.1:8766

답변은 Anthropic API를 호출하고, 실패하면 claude -p(헤드리스)로 대체한다. 접속 코드 칸은 아무 값이나 넣으면 된다.
"""

import http.server
import json
import os
import subprocess
import sys
import tempfile
import time
from concurrent.futures import ThreadPoolExecutor

import vectorize

MODEL = "claude-haiku-5-5"
PROMPT = json.loads((vectorize.HERE / "web" / "prompt.json").read_text(encoding="utf-8"))
DATA = {kind: vectorize.records(kind) for kind in vectorize.KINDS}


def search(vector):
    return {kind: sorted(({"id": r["id"], "score": sum(a * b for a, b in zip(r["values"], vector)), **r["metadata"]} for r in rows),
                         key=lambda h: -h["score"])[:5] for kind, rows in DATA.items()}


def generate(prompt: str) -> dict:
    try:
        import anthropic

        message = anthropic.Anthropic(api_key=os.environ["MY_ANTHROPHIC_API_KEY"]).messages.create(
            model=MODEL, max_tokens=4000, system=PROMPT["system"], messages=[{"role": "user", "content": prompt}],
            output_config={"effort": "low", "format": {"type": "json_schema", "schema": PROMPT["schema"]}})
        print("[api]", file=sys.stderr)
        return {**json.loads("".join(b.text for b in message.content if b.type == "text")), "via": "api"}
    except Exception as e:
        print(f"API 호출 실패, claude -p로 대체합니다: {type(e).__name__}", file=sys.stderr)
    command = ["claude", "-p", "--model", MODEL, "--effort", "low", "--safe-mode", "--tools", "", "--no-session-persistence",
               "--system-prompt", PROMPT["system"], "--output-format", "json",
               "--json-schema", json.dumps(PROMPT["schema"], ensure_ascii=False)]
    with tempfile.TemporaryDirectory() as cwd:
        done = subprocess.run(command, input=prompt, capture_output=True, encoding="utf-8", cwd=cwd, timeout=180, check=True)
    print("[claude -p]", file=sys.stderr)
    return {**json.loads(done.stdout)["structured_output"], "via": "claude -p"}


def answer(question: str, hits: list) -> dict:
    context = "\n".join(f'<chunk number="{h["number"]}">\n{h["text"]}\n</chunk>' for h in hits)
    started = time.time()
    try:
        data = generate(f"<context>\n{context}\n</context>\n\n<question>\n{question}\n</question>")
    except Exception as e:
        print(f"답변 실패: {e}", file=sys.stderr)
        return {"error": "답변을 생성하지 못했습니다."}
    numbers = {h["number"] for h in hits}
    ok = data["answerable"]
    return {"answerable": ok, "answer": data["answer"] if ok else PROMPT["refusal"], "via": data["via"],
            "sources": [n for n in data["sources"] if n in numbers] if ok else [], "seconds": time.time() - started}


class Handler(http.server.SimpleHTTPRequestHandler):
    def __init__(self, *args):
        super().__init__(*args, directory=str(vectorize.HERE / "web"))

    def do_POST(self):
        body = json.loads(self.rfile.read(int(self.headers["content-length"])))
        out = search(body["vector"])
        if self.path == "/api/ask":
            with ThreadPoolExecutor(2) as pool:
                answers = dict(zip(out, pool.map(lambda hits: answer(body["question"], hits), out.values())))
            out = {"results": out, "answers": answers}
        self.send_response(200)
        self.send_header("content-type", "application/json")
        self.end_headers()
        self.wfile.write(json.dumps(out, ensure_ascii=False).encode())


if __name__ == "__main__":
    http.server.ThreadingHTTPServer(("127.0.0.1", 8766), Handler).serve_forever()
