"""검색·답변 페이지를 배포한다. Vectorize 권한이 있으면 Chroma의 두 컬렉션을 인덱스 2개에 올린다.

사용법: python parsing/vectorize.py   (CLOUDFLARE_API_TOKEN: Pages 편집, 선택: Vectorize 편집 권한. 답변 생성은 ACCESS_CODE, MY_ANTHROPHIC_API_KEY도 필요)
"""

import json
import os
import pathlib
import shutil
import sys
import tempfile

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


def upload(account: str, token: str) -> dict:
    """인덱스 2개를 만들어 올리고 Pages 바인딩을 돌려준다. 권한이 없으면 빈 값."""
    base = f"/accounts/{account}/vectorize/v2/indexes"
    try:
        existing = {i["name"] for i in deploy.call("GET", base, token) or []}
    except deploy.ApiError as e:
        if e.status != 403:
            raise
        print("Vectorize 권한이 없어(403) Worker가 직접 유사도를 계산하는 방식으로 배포합니다.", file=sys.stderr)
        return {}
    for kind, (_, _, index) in KINDS.items():
        if index not in existing:
            deploy.call("POST", base, token, {"name": index, "config": {"dimensions": 384, "metric": "cosine"}})
        rows = records(kind)
        body = "\n".join(json.dumps(r, ensure_ascii=False) for r in rows).encode()
        deploy.call("POST", f"{base}/{index}/upsert", token, body, "application/x-ndjson")
        print(f"{index}: {len(rows)}개 업로드")
    return {name: {"index_name": index} for name, _, index in KINDS.values()}


def main():
    token = os.environ.get("CLOUDFLARE_API_TOKEN") or sys.exit("환경변수 CLOUDFLARE_API_TOKEN이 없습니다.")
    account = deploy.account_id(token)
    bindings = upload(account, token)

    projects = f"/accounts/{account}/pages/projects"
    try:
        deploy.call("GET", f"{projects}/{PROJECT}", token)
    except deploy.ApiError as e:
        if e.status != 404:
            raise
        deploy.call("POST", projects, token, {"name": PROJECT, "production_branch": deploy.BRANCH})
    config = {"compatibility_date": "2026-09-01"}
    if bindings:
        config["vectorize_bindings"] = bindings
    code, key = os.environ.get("ACCESS_CODE"), os.environ.get("MY_ANTHROPHIC_API_KEY")
    if code and key:  # 접속 코드를 정했을 때만 키를 등록해 답변 생성을 켠다
        config["env_vars"] = {n: {"type": "secret_text", "value": v} for n, v in (("ACCESS_CODE", code), ("MY_ANTHROPHIC_API_KEY", key))}
    deploy.call("PATCH", f"{projects}/{PROJECT}", token, {"deployment_configs": {"production": config}})

    with tempfile.TemporaryDirectory() as folder:
        site = pathlib.Path(folder)
        shutil.copytree(HERE / "web", site, dirs_exist_ok=True)
        (site / "vectors.json").write_text(json.dumps({k: records(k) for k in KINDS}, ensure_ascii=False), encoding="utf-8")
        print("배포 완료:", deploy.deploy(site, PROJECT, token)["site"])


if __name__ == "__main__":
    main()
