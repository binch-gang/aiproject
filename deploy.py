"""Cloudflare API로 디렉터리를 Cloudflare Pages에 배포한다. wrangler는 쓰지 않는다.

사용법: python deploy.py <디렉터리> <프로젝트 이름>
    python deploy.py quizweb/public aiproject-quiz

환경변수: CLOUDFLARE_API_TOKEN (필수), CLOUDFLARE_ACCOUNT_ID (계정이 여러 개면 필수)

주의: 파일 업로드에 쓰는 pages/assets/* 경로는 wrangler가 사용하는 것으로,
Cloudflare 공개 API 문서에는 없어 예고 없이 바뀔 수 있다.
"""

import base64
import hashlib
import json
import mimetypes
import os
import pathlib
import sys
import urllib.error
import urllib.request
import uuid

API = "https://api.cloudflare.com/client/v4"
BRANCH = "main"
# 정적 파일이 아니라 배포 설정으로 따로 보내는 파일
SPECIAL = ("_worker.js", "_headers", "_redirects", "_routes.json")


class ApiError(RuntimeError):
    def __init__(self, status: int, message: str):
        super().__init__(f"HTTP {status}: {message}")
        self.status = status


def call(method: str, path: str, token: str, body: object = None, content_type: str = "application/json"):
    if body is not None and not isinstance(body, bytes):
        body = json.dumps(body).encode()
    headers = {"Authorization": f"Bearer {token}", "User-Agent": "pages-deploy"}
    if body is not None:
        headers["Content-Type"] = content_type
    request = urllib.request.Request(API + path, data=body, headers=headers, method=method)
    try:
        with urllib.request.urlopen(request, timeout=60) as response:
            data = json.load(response)
    except urllib.error.HTTPError as e:
        raise ApiError(e.code, e.read().decode(errors="replace")[:500]) from None
    if not data.get("success"):
        raise ApiError(200, json.dumps(data.get("errors"), ensure_ascii=False))
    return data.get("result")


def multipart(fields: dict, files: dict) -> tuple[bytes, str]:
    boundary = uuid.uuid4().hex
    parts = []
    for name, value in fields.items():
        parts.append(f'--{boundary}\r\nContent-Disposition: form-data; name="{name}"\r\n\r\n{value}\r\n'.encode())
    for name, content in files.items():
        head = (
            f'--{boundary}\r\nContent-Disposition: form-data; name="{name}"; filename="{name}"\r\n'
            "Content-Type: application/octet-stream\r\n\r\n"
        )
        parts.append(head.encode() + content + b"\r\n")
    parts.append(f"--{boundary}--\r\n".encode())
    return b"".join(parts), f"multipart/form-data; boundary={boundary}"


def account_id(token: str) -> str:
    if os.environ.get("CLOUDFLARE_ACCOUNT_ID"):
        return os.environ["CLOUDFLARE_ACCOUNT_ID"]
    accounts = call("GET", "/accounts", token)
    if len(accounts) != 1:
        sys.exit("CLOUDFLARE_ACCOUNT_ID를 지정하세요.")
    return accounts[0]["id"]


def deploy(directory: pathlib.Path, name: str, token: str) -> dict:
    project = f"/accounts/{account_id(token)}/pages/projects"
    try:
        info = call("GET", f"{project}/{name}", token)
    except ApiError as e:
        if e.status != 404:
            raise
        info = call("POST", project, token, {"name": name, "production_branch": BRANCH})
        print(f"프로젝트를 만들었습니다: {name}")

    manifest, assets = {}, {}
    for path in sorted(directory.rglob("*")):
        relative = path.relative_to(directory).as_posix()
        if not path.is_file() or relative in SPECIAL:
            continue
        value = base64.b64encode(path.read_bytes()).decode()
        # 내용 주소용 키. 내용이나 확장자가 바뀌면 값이 달라지면 된다.
        key = hashlib.sha256((value + path.suffix).encode()).hexdigest()[:32]
        manifest["/" + relative] = key
        assets[key] = {
            "key": key,
            "value": value,
            "base64": True,
            "metadata": {"contentType": mimetypes.guess_type(path.name)[0] or "application/octet-stream"},
        }

    if assets:
        jwt = call("GET", f"{project}/{name}/upload-token", token)["jwt"]
        missing = call("POST", "/pages/assets/check-missing", jwt, {"hashes": list(assets)})
        if missing:
            call("POST", "/pages/assets/upload", jwt, [assets[k] for k in missing])
        call("POST", "/pages/assets/upsert-hashes", jwt, {"hashes": list(assets)})
        print(f"파일 {len(assets)}개 중 {len(missing)}개 업로드")

    files = {f: (directory / f).read_bytes() for f in SPECIAL if (directory / f).is_file()}
    body, content_type = multipart({"manifest": json.dumps(manifest), "branch": BRANCH}, files)
    result = call("POST", f"{project}/{name}/deployments", token, body, content_type)
    return {"site": f"https://{info['subdomain']}", "deployment": result["url"]}


def main() -> None:
    if len(sys.argv) != 3 or not pathlib.Path(sys.argv[1]).is_dir():
        sys.exit("사용법: python deploy.py <디렉터리> <프로젝트 이름>")
    token = os.environ.get("CLOUDFLARE_API_TOKEN")
    if not token:
        sys.exit("환경변수 CLOUDFLARE_API_TOKEN이 없습니다.")
    try:
        result = deploy(pathlib.Path(sys.argv[1]), sys.argv[2], token)
    except (ApiError, OSError) as e:
        sys.exit(f"배포 실패: {e}")
    print(f"배포 완료: {result['site']}\n이번 배포: {result['deployment']}")


if __name__ == "__main__":
    main()
