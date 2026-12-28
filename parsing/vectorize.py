"""Chroma의 두 컬렉션을 Cloudflare Vectorize 인덱스 2개에 올리고 검색 페이지를 배포한다.

사용법: python parsing/vectorize.py   (CLOUDFLARE_API_TOKEN: Pages 편집, Vectorize 편집 권한 필요)
"""

import json
import os
import pathlib
import sys

import chromadb
from chromadb.config import Settings

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
import deploy  # noqa: E402

PROJECT = "aiproject-search"
KINDS = {"fixed": ("FIXED", "peach_oath_fixed", "peach-oath-fixed"),
         "recursive": ("RECURSIVE", "peach_oath_recursive", "peach-oath-recursive")}


def records(kind: str) -> list[dict]:
    client = chromadb.PersistentClient(path=str(HERE / "chroma"), settings=Settings(anonymized_telemetry=False))
    data = client.get_collection(KINDS[kind][1]).get(include=["embeddings", "documents", "metadatas"])
    return [{"id": i, "values": [float(x) for x in vector],
             "metadata": {"number": m["id"], "start": m["start"], "end": m["end"], "length": m["length"], "text": doc}}
            for i, vector, doc, m in zip(data["ids"], data["embeddings"], data["documents"], data["metadatas"])]


def main():
    token = os.environ.get("CLOUDFLARE_API_TOKEN") or sys.exit("환경변수 CLOUDFLARE_API_TOKEN이 없습니다.")
    account = deploy.account_id(token)
    base = f"/accounts/{account}/vectorize/v2/indexes"
    existing = {i["name"] for i in deploy.call("GET", base, token) or []}
    for kind, (_, _, index) in KINDS.items():
        if index not in existing:
            deploy.call("POST", base, token, {"name": index, "config": {"dimensions": 384, "metric": "cosine"}})
        rows = records(kind)
        body = "\n".join(json.dumps(r, ensure_ascii=False) for r in rows).encode()
        deploy.call("POST", f"{base}/{index}/upsert", token, body, "application/x-ndjson")
        print(f"{index}: {len(rows)}개 업로드")

    projects = f"/accounts/{account}/pages/projects"
    try:
        deploy.call("GET", f"{projects}/{PROJECT}", token)
    except deploy.ApiError as e:
        if e.status != 404:
            raise
        deploy.call("POST", projects, token, {"name": PROJECT, "production_branch": deploy.BRANCH})
    bindings = {name: {"index_name": index} for name, _, index in KINDS.values()}
    deploy.call("PATCH", f"{projects}/{PROJECT}", token,
                {"deployment_configs": {"production": {"vectorize_bindings": bindings, "compatibility_date": "2026-09-01"}}})
    print("배포 완료:", deploy.deploy(HERE / "web", PROJECT, token)["site"])


if __name__ == "__main__":
    main()
