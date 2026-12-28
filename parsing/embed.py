"""청크를 multilingual-e5-small로 임베딩해 Chroma의 두 컬렉션에 저장한다.

사용법: python parsing/embed.py                  # 저장
        python parsing/embed.py "질문" ["질문"…]  # 두 컬렉션에서 검색
"""

import json
import pathlib
import sys

import chromadb
from chromadb.config import Settings
from sentence_transformers import SentenceTransformer

MODEL = "intfloat/multilingual-e5-small"
HERE = pathlib.Path(__file__).parent
COLLECTIONS = {"fixed": "peach_oath_fixed", "recursive": "peach_oath_recursive"}


def main():
    model = SentenceTransformer(MODEL, device="cpu")
    client = chromadb.PersistentClient(path=str(HERE / "chroma"), settings=Settings(anonymized_telemetry=False))

    # E5는 저장 문장에 "passage: ", 질문에 "query: "를 붙여야 한다.
    def embed(prefix, texts):
        return model.encode([prefix + t for t in texts], normalize_embeddings=True).tolist()

    if len(sys.argv) > 1:
        for question, vector in zip(sys.argv[1:], embed("query: ", sys.argv[1:])):
            print(f"\n질문: {question}")
            for kind, name in COLLECTIONS.items():
                found = client.get_collection(name).query(query_embeddings=[vector], n_results=3)
                for rank, (cid, doc, distance) in enumerate(zip(found["ids"][0], found["documents"][0], found["distances"][0]), 1):
                    print(f"  [{kind} {rank}] {cid} 유사도 {1 - distance:.3f} | {' '.join(doc.split())[:80]}")
        return

    existing = {c.name for c in client.list_collections()}
    for kind, name in COLLECTIONS.items():
        rows = json.loads((HERE / "chunks" / f"{kind}.json").read_text(encoding="utf-8"))
        if name in existing:
            client.delete_collection(name)  # 다시 실행해도 중복되지 않게
        collection = client.create_collection(name, configuration={"hnsw": {"space": "cosine"}},
                                              metadata={"model": MODEL, "chunking": kind, "size": 200, "overlap": 40})
        texts = [r["text"] for r in rows]
        collection.add(ids=[f"{kind}-{r['id']:03d}" for r in rows], documents=texts, embeddings=embed("passage: ", texts),
                       metadatas=[{k: r[k] for k in ("id", "start", "end", "length", "overlap")} for r in rows])
        sample = collection.get(limit=1, include=["embeddings"])
        print(f"{name}: {collection.count()}개, {len(sample['embeddings'][0])}차원")


if __name__ == "__main__":
    main()
