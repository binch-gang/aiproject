"""아티팩트용 한 파일(index.html)을 만든다. 게임 규칙과 에이전트 지시문은 ../web/_worker.js에서 그대로 가져온다.

화면은 src/의 네 파일로 나뉜다: style.css(스타일), body.html(틀), art.js(그림), ui.js(동작).

사용법: python mystery/artifact/build.py
"""

import pathlib
import re

HERE = pathlib.Path(__file__).parent
SRC = HERE / "src"
read = lambda name: (SRC / name).read_text(encoding="utf-8")

worker = (HERE.parent / "web" / "_worker.js").read_text(encoding="utf-8")
game = worker[: worker.index("// 상태는 클라이언트")]
game = re.sub(r"^export async function callApi.*?^}\n", "", game, flags=re.S | re.M)
game = re.sub(r"^/\*\* 에이전트 루프.*?^}\n", "", game, flags=re.S | re.M)

FONTS = "https://fonts.googleapis.com/css2?family=Gaegu&family=IBM+Plex+Sans+KR:wght@400;600&family=Song+Myung&display=swap"
SEARCH = (
    "눈 속의 천문대는 폭설에 갇힌 천문대에서 벌어진 사건을 푸는 추리 게임입니다. "
    "AI가 연기하는 용의자 세 명에게 질문하고 증거를 내밀어 단서를 모은 뒤 범인을 지목하면 심판이 점수를 매깁니다. "
    "눈 내리는 밤 풍경과 인물 초상, 증거 수첩으로 꾸민 어두운 청록색 화면입니다. 탐정 심문 게임, 머더 미스터리."
)
page = f"""<!DOCTYPE html>
<html lang="ko"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>눈 속의 천문대</title>
<meta name="claude:search" content="{SEARCH}">
<link rel="stylesheet" href="{FONTS}">
<style>
{read("style.css")}</style></head><body>
{read("body.html")}<script>
{{
{game}
{read("art.js")}
{read("ui.js")}}}
</script></body></html>
"""
(HERE / "index.html").write_text(page, encoding="utf-8")
print(len(page), "자")
