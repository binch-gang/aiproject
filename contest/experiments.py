"""검증 30쌍으로 베이스라인의 실패 원인을 나누고, 개선안을 하나씩 바꿔 점수를 비교한다.

사용법: python contest/experiments.py <baseline.py가 만든 chroma_db 경로>
"""

import json
import math
import re
import sys
from collections import Counter

import chromadb
import numpy as np
from sentence_transformers import CrossEncoder, SentenceTransformer

import evaluate as ev
import make_validation as mv

OUT = mv.OUT
rows = json.loads((OUT / "validation.json").read_text(encoding="utf-8"))
pages = json.loads((OUT / "parsed_pages.json").read_text(encoding="utf-8"))
ranges = ev.rider_ranges(pages)
rider_at = lambda n: next((k for k, v in ranges.items() if n in v), None)

data = chromadb.PersistentClient(sys.argv[1]).get_collection("contest").get(include=["embeddings", "documents", "metadatas"])
order = sorted(range(len(data["ids"])), key=lambda i: data["ids"][i])
docs = [data["documents"][i] for i in order]
page = [data["metadatas"][i]["page"] for i in order]
base_vectors = np.array([data["embeddings"][i] for i in order])


def headers() -> list[str]:
    """청크마다 '특약 이름 + 그 청크가 시작되는 조항 제목'."""
    out, article, current, cursor = [], "", 0, 0
    for doc, n in zip(docs, page):
        if n != current:
            for skipped in pages[current:n - 1]:
                found = re.findall(r"^#+\s*(제\d+조.*)$", skipped, re.M)
                article = found[-1] if found else article
            current, cursor = n, 0
        at = max(pages[n - 1].find(doc[:60], cursor), 0)
        cursor = at
        found = re.findall(r"^#+\s*(제\d+조.*)$", pages[n - 1][:at + 80], re.M)
        out.append(" ".join(x for x in (rider_at(n), (found[-1] if found else article).replace("*", "").strip()) if x))
    return out


# 정답 판정표: gold[q][c] = 청크 c가 문항 q의 정답인가
asked = [(r if (r := rider_at(q["page_start"])) and r in q["question"] else None) for q in rows]
gold = np.zeros((len(rows), len(docs)), dtype=bool)
for i, q in enumerate(rows):
    e = ev.grams(q["evidence"])
    for j, doc in enumerate(docs):
        gold[i, j] = len(e & ev.grams(doc[:500])) / len(e) >= 0.7 and (asked[i] is None or rider_at(page[j]) == asked[i])


def score(ranking) -> dict:
    ranks = [next((k for k, j in enumerate(r[:5], 1) if gold[i, j]), None) for i, r in enumerate(ranking)]
    return {"MRR@5": round(sum(1 / k for k in ranks if k) / len(ranks), 4), "Hit@1": round(sum(k == 1 for k in ranks) / 30, 4),
            "Hit@5": round(sum(bool(k) for k in ranks) / 30, 4)}


def dense(model_name, texts, query_prefix="", passage_prefix="", vectors=None):
    model = SentenceTransformer(model_name, device="cpu")
    if vectors is None:
        vectors = model.encode([passage_prefix + t for t in texts], normalize_embeddings=True, batch_size=16)
    queries = model.encode([query_prefix + q["question"] for q in rows], normalize_embeddings=True)
    return queries @ np.array(vectors).T


tokens = lambda s: [w[i:i + 2] for w in re.findall(r"[가-힣A-Za-z0-9]+", s) for i in range(max(len(w) - 1, 1))]


def bm25(texts):
    """글자 2-gram BM25 (형태소 분석기 없이 한국어 조사를 견딘다)."""
    counts = [Counter(tokens(t)) for t in texts]
    lengths = np.array([sum(c.values()) for c in counts])
    df = Counter(w for c in counts for w in c)
    out = np.zeros((len(rows), len(texts)))
    for i, q in enumerate(rows):
        for w in set(tokens(q["question"])):
            if w not in df:
                continue
            idf = math.log(1 + (len(texts) - df[w] + 0.5) / (df[w] + 0.5))
            tf = np.array([c[w] for c in counts])
            out[i] += idf * tf * 2.5 / (tf + 1.5 * (0.25 + 0.75 * lengths / lengths.mean()))
    return out


ranked = lambda scores: np.argsort(-scores, axis=1, kind="stable")


def rrf(*scores):
    total = 0
    for s in scores:
        total = total + 1 / (60 + np.argsort(ranked(s), axis=1) + 1)
    return total


def rerank(scores, texts, depth=20):
    model = CrossEncoder("BAAI/bge-reranker-v2-m3", device="cpu", max_length=768)
    out = []
    for i, row in enumerate(ranked(scores)[:, :depth]):
        s = model.predict([(rows[i]["question"], texts[j]) for j in row], batch_size=4, show_progress_bar=False)
        out.append(row[np.argsort(-s, kind="stable")])
    return out


def rider_filter(scores):
    out = scores.copy()
    for i, name in enumerate(asked):
        if name:
            out[i][[rider_at(n) != name for n in page]] = -1e9
    return out


report = {}


def log(name, ranking):
    report[name] = score(ranking)
    print(name, json.dumps(report[name]), flush=True)
    (OUT / "experiments.json").write_text(json.dumps(report, ensure_ascii=False, indent=1), encoding="utf-8")


head = headers()
withhead = [f"{h}\n{d}" for h, d in zip(head, docs)]
base = dense("intfloat/multilingual-e5-small", docs, "query: ", "passage: ", base_vectors)

# 1. 실패 원인 나누기
position = [next((k for k, j in enumerate(r, 1) if gold[i, j]), None) for i, r in enumerate(ranked(base))]
buckets = Counter("청크 없음" if p is None else "1위" if p == 1 else "2~5위" if p <= 5 else "6~20위" if p <= 20 else "21~100위" if p <= 100 else "100위 밖" for p in position)
print("베이스라인 정답 순위 분포:", dict(buckets))
print("문항별 정답 순위:", {q["id"]: p for q, p in zip(rows, position) if p != 1})
template = json.loads(open(sys.argv[1] + "/../submission_template.json", encoding="utf-8").read())["results"]
print("특약 이름이 든 질문: 검증", sum("특약" in q["question"] for q in rows), "/ 30, 대회", sum("특약" in q["question"] for q in template), "/", len(template))

# 2. 한 가지씩 바꾸기
log("A 베이스라인", ranked(base))
small_head = dense("intfloat/multilingual-e5-small", withhead, "query: ", "passage: ")
log("B 청크 앞에 특약·조항 제목", ranked(small_head))
log("C 질문의 특약으로 필터", ranked(rider_filter(base)))
log("D BM25 결합", ranked(rrf(base, bm25(docs))))
log("E 재순위화(상위 20)", rerank(base, docs))
log("F 임베딩 e5-base", ranked(dense("intfloat/multilingual-e5-base", docs, "query: ", "passage: ")))
m3 = dense("BAAI/bge-m3", docs)
log("G 임베딩 bge-m3", ranked(m3))

# 3. 조합
m3_head = dense("BAAI/bge-m3", withhead)
log("H 제목 + bge-m3", ranked(m3_head))
hybrid = rrf(m3_head, bm25(withhead))
log("I 제목 + bge-m3 + BM25", ranked(hybrid))
log("J I + 재순위화", rerank(hybrid, withhead))
log("K J + 특약 필터", rerank(rider_filter(hybrid), withhead))
