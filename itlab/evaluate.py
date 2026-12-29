"""평가 사례를 기법 조합별로 실행해 정확도를 출력한다.

사용법: python -m itlab.evaluate               # 기본 vs 전체 기법
       python -m itlab.evaluate task,fewshot   # 지정한 조합
"""

import asyncio
import sys
from concurrent.futures import ThreadPoolExecutor

from . import core, llm, pipeline
from .app import CASES


async def _call(system, prompt, schema):
    return llm._local(system, prompt, schema)


def one(case, techniques):
    try:
        output = asyncio.run(pipeline.run(case["text"], techniques, _call))
    except Exception as e:
        print(f"{case['id']} 실패: {e}", file=sys.stderr)
        return None
    return core.grade(case["gold"], output["result"]), output


def main():
    combos = [a.split(",") if a else [] for a in sys.argv[1:]] or [[], list(core.TECHNIQUES)]
    for combo in combos:
        techniques = core.clean_techniques(combo)
        with ThreadPoolExecutor(4) as pool:
            rows = list(pool.map(lambda c: one(c, techniques), CASES))
        done = [(c, r) for c, r in zip(CASES, rows) if r]
        print(f"\n== {','.join(techniques) or '기본'}: {len(done)}/{len(CASES)}건 ==")
        for key in ("labels", "asset_id", "os", "symptom", "score"):
            print(f"  {key}: {sum(r[0][key] for _, r in done)}/{len(done)}")
        print(f"  전 항목 정답: {sum(all(r[0].values()) for _, r in done)}/{len(done)}")
        for case, (marks, output) in done:
            wrong = [k for k, ok in marks.items() if not ok]
            if wrong:
                shown = {k: output["result"].get(k) for k in wrong}
                print(f"  - {case['id']} {case['note']}: {shown}")


if __name__ == "__main__":
    main()
