"""평가 질문 10개로 두 컬렉션의 검색 성능(Hit@1, MRR)을 잰다.

사용법: python parsing/evaluate.py
정답 판정은 두 방식에 같게 적용한다: 근거 구절 전체를 담은 청크(주 지표), 절반 이상을 담은 청크(참고).
"""

import csv
import json
import pathlib

import chromadb
from chromadb.config import Settings
from sentence_transformers import SentenceTransformer

HERE = pathlib.Path(__file__).parent
KINDS = ("fixed", "recursive")


def main():
    text = (HERE / "results" / "docling.md").read_text(encoding="utf-8")
    questions = json.loads((HERE / "eval" / "questions.json").read_text(encoding="utf-8"))
    client = chromadb.PersistentClient(path=str(HERE / "chroma"), settings=Settings(anonymized_telemetry=False))
    model = SentenceTransformer("intfloat/multilingual-e5-small", device="cpu")
    vectors = model.encode(["query: " + q["question"] for q in questions], normalize_embeddings=True).tolist()

    rows = []
    for q, vector in zip(questions, vectors):
        evidence = q["evidence"].strip('"')
        start = text.index(evidence, q["start"])
        end = start + len(evidence)
        row = {"id": q["id"], "question": q["question"], "answer": q["answer"], "evidence": evidence}
        for kind in KINDS:
            collection = client.get_collection(f"peach_oath_{kind}")
            found = collection.query(query_embeddings=[vector], n_results=collection.count())  # 전체 순위
            hits = []
            for doc, meta, distance in zip(found["documents"][0], found["metadatas"][0], found["distances"][0]):
                covered = max(min(end, meta["end"]) - max(start, meta["start"]), 0) / (end - start)
                hits.append({"number": meta["id"], "score": 1 - distance, "covered": covered, "text": doc})
            for suffix, need in (("", 1.0), ("_half", 0.5)):
                rank = next((i for i, h in enumerate(hits, 1) if h["covered"] >= need), None)
                row[f"{kind}_rank{suffix}"] = rank
            row[f"{kind}_top3"] = hits[:3]
        rows.append(row)

    summary = {}
    for kind in KINDS:
        summary[kind] = {}
        for suffix, label in (("", "full"), ("_half", "half")):
            ranks = [r[f"{kind}_rank{suffix}"] for r in rows]
            summary[kind][label] = {"hit1": sum(x == 1 for x in ranks) / len(ranks), "mrr": sum(1 / x for x in ranks if x) / len(ranks),
                                    "found": sum(x is not None for x in ranks)}
    out = HERE / "eval"
    (out / "results.json").write_text(json.dumps({"summary": summary, "rows": rows}, ensure_ascii=False, indent=1), encoding="utf-8")
    keys = ["id", "question", "evidence"] + [f"{k}_rank{s}" for k in KINDS for s in ("", "_half")]
    with open(out / "results.csv", "w", newline="", encoding="utf-8-sig") as f:
        writer = csv.DictWriter(f, fieldnames=keys, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(rows)
    print(json.dumps(summary, indent=1))
    for r in rows:
        print(r["id"], *[(k, r[f"{k}_rank"], r[f"{k}_rank_half"]) for k in KINDS])


if __name__ == "__main__":
    main()
