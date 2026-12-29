"""화면 소스(ui/)로 두 가지 페이지를 만든다.

- artifact/index.html: 게임 규칙을 브라우저에서 돌리고 아티팩트의 Claude를 부르는 한 파일
- web/index.html: 서버(web/_worker.js)의 API를 부르는 웹 페이지. 범인과 단서 조건은 넣지 않는다.

게임 규칙과 에이전트 지시문은 web/_worker.js 한 곳에만 있다.

사용법: python mystery/build.py   (node가 필요하다)
"""

import json
import pathlib
import re
import subprocess

HERE = pathlib.Path(__file__).parent
read = lambda name: (HERE / "ui" / name).read_text(encoding="utf-8")

worker = (HERE / "web" / "_worker.js").read_text(encoding="utf-8")
game = worker[: worker.index("// 상태는 클라이언트")]
game = re.sub(r"^export async function callApi.*?^}\n", "", game, flags=re.S | re.M)
game = re.sub(r"^/\*\* 에이전트 루프.*?^}\n", "", game, flags=re.S | re.M)

# 웹 페이지에는 공개해도 되는 값만 넣는다: 사건 개요, 질문 수, 증거 개수, 용의자의 이름과 직업.
PUBLIC = """
console.log(JSON.stringify({ CASE, MAX_QUESTIONS, TOTAL: Object.keys(EVIDENCE).length,
  SUSPECTS: Object.fromEntries(Object.entries(SUSPECTS).map(([id, s]) => [id, { name: s.name, role: s.role }])) }));
"""
public = json.loads(subprocess.run(["node", "-"], input=game + PUBLIC, capture_output=True, text=True, check=True).stdout)
constants = "".join(f"const {name} = {json.dumps(value, ensure_ascii=False).replace('<', chr(92) + 'u003c')};\n" for name, value in public.items())

FONTS = "https://fonts.googleapis.com/css2?family=Gaegu&family=IBM+Plex+Sans+KR:wght@400;600&family=Song+Myung&display=swap"
ABOUT = (
    "눈 속의 천문대는 폭설에 갇힌 천문대에서 벌어진 사건을 푸는 추리 게임입니다. "
    "AI가 연기하는 용의자 세 명에게 질문하고 증거를 내밀어 단서를 모은 뒤 범인을 지목하면 심판이 점수를 매깁니다. "
)
LOOKS = "눈 내리는 밤 풍경과 인물 초상, 증거 수첩으로 꾸민 어두운 청록색 화면입니다. 탐정 심문 게임, 머더 미스터리."
GATE = '<input id="code" type="password" autocomplete="off" placeholder="접속 코드" aria-label="접속 코드">'
TARGETS = {
    "artifact": {
        "meta": f'<meta name="claude:search" content="{ABOUT}{LOOKS}">',
        "gate": "",
        "note": "처음 질문할 때 Claude 사용 허용을 묻고, 사용량은 플레이하는 사람의 계정에서 나갑니다.",
        "script": game + read("artifact.js"),
    },
    "web": {
        "meta": f'<meta name="description" content="{ABOUT.strip()}">',
        "gate": GATE,
        "note": "접속 코드는 이 게임을 만든 사람에게 받으세요.",
        "script": constants + read("web.js"),
    },
}

for name, target in TARGETS.items():
    body = read("body.html").replace("<!--GATE-->", target["gate"]).replace("<!--NOTE-->", target["note"])
    page = f"""<!DOCTYPE html>
<html lang="ko"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>눈 속의 천문대</title>
{target["meta"]}
<link rel="stylesheet" href="{FONTS}">
<style>
{read("style.css")}</style></head><body>
{body}<script>
{{
{target["script"]}
{read("art.js")}
{read("ui.js")}}}
</script></body></html>
"""
    (HERE / name / "index.html").write_text(page, encoding="utf-8")
    print(name, len(page), "자")
