"""웹에서 바로 풀 문제집(public/quizzes.json)을 quiz.py로 생성한다.

사용법: python quizweb/build_bank.py "주제1" "주제2" ...
"""

import json
import pathlib
import sys

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))

import quiz  # noqa: E402

topics = sys.argv[1:]
if not topics:
    sys.exit('사용법: python quizweb/build_bank.py "주제1" "주제2" ...')
sets = [{"topic": t, "questions": quiz.generate(f"문제를 5개 만들어 주세요.\n주제: {t}", 5)} for t in topics]
(HERE / "public" / "quizzes.json").write_text(
    json.dumps(sets, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
)
