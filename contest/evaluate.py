"""검증 데이터 30쌍으로 베이스라인 검색(Vector Top-5)의 MRR@5, Hit@1, Hit@5를 잰다.

사용법: python contest/evaluate.py <baseline.py가 만든 chroma_db 경로>
정답 판정(대회 안내를 따른 근사): passage가 근거 글자 2-gram의 70% 이상을 담고,
질문이 특약을 지정했으면 그 특약 쪽의 passage여야 한다.
"""

import csv
import json
import pathlib
import re
import sys

import chromadb
import numpy as np
from sentence_transformers import SentenceTransformer

import make_validation as mv

OUT = mv.OUT


def grams(text: str) -> set[str]:
    s = re.sub(r"<br>|[\s|#*`_\-]", "", text)
    return {s[i:i + 2] for i in range(len(s) - 1)}


def rider_ranges(pages: list[str]) -> dict:
    """특약 이름 → 쪽 범위. 머리글이 처음 나온 쪽부터 다음 특약 직전(마지막 특약은 마지막 머리글 다음 쪽)까지."""
    seen = {}
    for n, page in enumerate(pages, 1):
        for line in page.splitlines():
            found = mv.RIDER.fullmatch(line.strip().replace("*", "").strip("`"))
            if found:
                seen.setdefault(found[1].strip(), []).append(n)
    order = sorted(seen, key=lambda name: seen[name][0])
    return {name: range(seen[name][0], seen[order[i + 1]][0] if i + 1 < len(order) else seen[name][-1] + 2)
            for i, name in enumerate(order)}


def main():
    rows = json.loads((OUT / "validation.json").read_text(encoding="utf-8"))
    pages = json.loads((OUT / "parsed_pages.json").read_text(encoding="utf-8"))
    col = chromadb.PersistentClient(sys.argv[1]).get_collection("contest")
    model = SentenceTransformer("intfloat/multilingual-e5-small", device="cpu")
    vectors = model.encode(["query: " + r["question"] for r in rows], normalize_embeddings=True).tolist()
    # Chroma 근사 검색(HNSW)은 실행마다 결과가 달라질 수 있어, 저장된 벡터를 전부 비교한다.
    data = col.get(include=["embeddings", "documents", "metadatas"])
    order = np.argsort(-(np.array(vectors) @ np.array(data["embeddings"]).T), axis=1, kind="stable")[:, :5]
    found = {key: [[data[key][i] for i in row] for row in order] for key in ("documents", "metadatas")}

    ranges = rider_ranges(pages)
    page_rider = lambda n: next((name for name, span in ranges.items() if n in span), None)
    print({name: (span.start, span.stop - 1) for name, span in ranges.items()}, file=sys.stderr)

    result = []
    for r, docs, metas in zip(rows, found["documents"], found["metadatas"]):
        rider = page_rider(r["page_start"])
        asked = rider if rider and rider in r["question"] else None
        evidence = grams(r["evidence"])
        top, rank, text_rank = [], None, None
        for i, (doc, meta) in enumerate(zip(docs, metas), 1):
            cover = len(evidence & grams(doc[:500])) / len(evidence)
            passage_rider = page_rider(meta["page"])
            same = asked is None or passage_rider == asked
            if cover >= 0.7:
                text_rank = text_rank or i
                if same:
                    rank = rank or i
            top.append({"rank": i, "page": meta["page"], "rider": passage_rider, "coverage": round(cover, 3), "text": doc})
        result.append({"id": r["id"], "question": r["question"], "page": r["page_start"], "asked_rider": asked,
                       "rank": rank, "rank_text_only": text_rank, "top5": top})

    def score(key):
        ranks = [x[key] for x in result]
        return {"MRR@5": round(sum(1 / k for k in ranks if k) / len(ranks), 4),
                "Hit@1": round(sum(k == 1 for k in ranks) / len(ranks), 4),
                "Hit@5": round(sum(k is not None for k in ranks) / len(ranks), 4)}

    summary = {"with_rider_rule": score("rank"), "text_only": score("rank_text_only")}
    (OUT / "baseline_results.json").write_text(json.dumps({"summary": summary, "rows": result}, ensure_ascii=False, indent=1), encoding="utf-8")
    with open(OUT / "baseline_results.csv", "w", newline="", encoding="utf-8-sig") as f:
        w = csv.DictWriter(f, fieldnames=["id", "question", "page", "asked_rider", "rank", "rank_text_only"], extrasaction="ignore")
        w.writeheader()
        w.writerows(result)
    print(json.dumps(summary))
    for x in result:
        if x["rank"] != 1:
            print(x["id"], x["rank"], x["rank_text_only"], "p%d" % x["page"], "asked=%s" % (x["asked_rider"] or "-")[:6],
                  "| top:", [(t["page"], (t["rider"] or "-")[:4], t["coverage"]) for t in x["top5"][:3]])


if __name__ == "__main__":
    main()
