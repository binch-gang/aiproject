"""아티팩트용 한 파일(index.html)을 만든다. 게임 규칙과 에이전트 지시문은 ../web/_worker.js에서 그대로 가져온다.

사용법: python mystery/artifact/build.py
"""

import pathlib
import re

HERE = pathlib.Path(__file__).parent
worker = (HERE.parent / "web" / "_worker.js").read_text(encoding="utf-8")
game = worker[: worker.index("// 상태는 클라이언트")]
game = re.sub(r"^export async function callApi.*?^}\n", "", game, flags=re.S | re.M)
game = re.sub(r"^/\*\* 에이전트 루프.*?^}\n", "", game, flags=re.S | re.M)
page = (HERE / "template.html").read_text(encoding="utf-8").replace("/*GAME*/", game)
(HERE / "index.html").write_text(page, encoding="utf-8")
print(len(page), "자")
