"""FastAPI 퀴즈 서비스를 Cloudflare API로 배포한다. wrangler는 쓰지 않는다.

1. PyPI에서 FastAPI와 Workers용 패키지를 받는다.
2. 서비스 폴더(quizapi/ 또는 itlab/)를 Python Worker로 올린다.
3. pages.dev 주소를 주는 Pages 프로젝트(proxy/)에 그 Worker를 연결해 배포한다.

사용법: python deploy_api.py [quiz|itlab|modops]   # 생략하면 quiz
환경변수: CLOUDFLARE_API_TOKEN (필수)
    MY_ANTHROPHIC_API_KEY, ACCESS_CODE: 둘 다 있으면 Worker 비밀값으로 등록(실시간 출제 켜짐).
    없으면 이미 등록된 비밀값을 유지한다.
"""

import json
import os
import pathlib
import shutil
import subprocess
import sys
import tempfile

import deploy

ROOT = pathlib.Path(__file__).resolve().parent
SERVICES = {  # 이름: (폴더, Worker·Pages 이름)
    "quiz": ("quizapi", "aiproject-quiz-api"),
    "itlab": ("itlab", "aiproject-itlab"),
    "modops": ("modops", "aiproject-modops"),
}
KV_SERVICES = {"modops": "REPORTS"}  # 저장소(KV)를 붙일 서비스: 바인딩 이름
LOCAL_ONLY = {"__init__.py", "build_bank.py", "build_cases.py", "build_data.py", "build_eval.py", "evaluate.py"}
COMPATIBILITY_DATE = "2026-09-01"  # 2025-09-29 ~ 2026-09-07이면 Python 3.13
# 최신 FastAPI는 시작할 때 난수를 만드는 OpenTelemetry를 불러와 Worker가 시작하지 못한다.
# pydantic_core는 Workers 런타임과 맞는 버전이어야 한다(2.41.5, 2.5x는 Worker가 시작하지 못했다).
PACKAGES = ["fastapi==0.128.0", "pydantic==2.10.6"]
PYODIDE_INDEX = "https://index.pyodide.org/0.28.3"  # pydantic_core의 Workers용 빌드
SDK = "workers-runtime-sdk==1.9.7"


def pip_install(target: pathlib.Path, *args: str) -> None:
    subprocess.run(
        ["uv", "tool", "run", "pip", "install", "-q", "--disable-pip-version-check",
         "--target", str(target), "--only-binary=:all:", "--python-version", "3.13", *args],
        check=True,
    )


def collect_modules(build: pathlib.Path, source: pathlib.Path) -> dict[str, tuple[bytes, str]]:
    vendor = build / "vendor"
    pip_install(vendor, "--implementation", "cp", "--abi", "cp313",
                "--platform", "pyodide_2025_0_wasm32", "--platform", "any",
                "--extra-index-url", PYODIDE_INDEX, *PACKAGES)
    sdk = build / "sdk"
    pip_install(sdk, "--no-deps", SDK)

    modules = {}

    def add(path: pathlib.Path, name: str) -> None:
        kind = "text/x-python" if path.suffix == ".py" else "application/octet-stream"
        modules[name] = (path.read_bytes(), kind)

    for base, root in ((vendor, vendor), (sdk, sdk / "workers")):
        for path in sorted(root.rglob("*")):
            relative = path.relative_to(base)
            if not path.is_file() or path.suffix in (".pyc", ".pyi") or relative.parts[0] == "bin":
                continue
            add(path, f"python_modules/{relative.as_posix()}")
    for path in sorted(source.glob("*.py")):
        if path.name not in LOCAL_ONLY:
            add(path, path.name)
    modules["page.html"] = ((source / "page.html").read_bytes(), "text/plain")
    for path in sorted(source.glob("*.json")):
        if path.name != "evalset.json":
            add(path, path.name)
    for path in sorted(source.glob("prompts/*.md")):
        modules[f"prompts/{path.name}"] = (path.read_bytes(), "text/plain")
    for name, path in (("game.html", source / "game" / "index.html"), ("report.js", source / "report.js")):
        if path.exists():
            modules[name] = (path.read_bytes(), "text/plain")
    return modules


def kv_namespace(account: str, token: str, title: str) -> str:
    base = f"/accounts/{account}/storage/kv/namespaces"
    for item in deploy.call("GET", f"{base}?per_page=100", token):
        if item["title"] == title:
            return item["id"]
    return deploy.call("POST", base, token, {"title": title})["id"]


def upload_worker(account: str, token: str, worker: str, modules: dict, bindings: list) -> None:
    metadata = {
        "main_module": "main.py",
        "compatibility_date": COMPATIBILITY_DATE,
        "compatibility_flags": ["python_workers"],
        "keep_bindings": ["secret_text"],
        "bindings": list(bindings),
    }
    key, code = os.environ.get("MY_ANTHROPHIC_API_KEY"), os.environ.get("ACCESS_CODE")
    if key and code:
        metadata["bindings"] += [
            {"type": "secret_text", "name": "MY_ANTHROPHIC_API_KEY", "text": key},
            {"type": "secret_text", "name": "ACCESS_CODE", "text": code},
        ]
    boundary = "----quizapi" + os.urandom(12).hex()
    parts = [("metadata", None, json.dumps(metadata).encode(), "application/json")]
    parts += [(name, name, content, kind) for name, (content, kind) in modules.items()]
    body = b""
    for name, filename, content, kind in parts:
        disposition = f'form-data; name="{name}"' + (f'; filename="{filename}"' if filename else "")
        body += f"--{boundary}\r\nContent-Disposition: {disposition}\r\nContent-Type: {kind}\r\n\r\n".encode()
        body += content + b"\r\n"
    body += f"--{boundary}--\r\n".encode()
    deploy.call("PUT", f"/accounts/{account}/workers/scripts/{worker}", token, body,
                f"multipart/form-data; boundary={boundary}")


def bind_pages(account: str, token: str, name: str) -> None:
    project = f"/accounts/{account}/pages/projects"
    try:
        deploy.call("GET", f"{project}/{name}", token)
    except deploy.ApiError as e:
        if e.status != 404:
            raise
        deploy.call("POST", project, token, {"name": name, "production_branch": deploy.BRANCH})
    config = {"compatibility_date": COMPATIBILITY_DATE,
              "services": {"API": {"service": name, "environment": "production"}}}
    deploy.call("PATCH", f"{project}/{name}", token, {"deployment_configs": {"production": config}})


def main() -> None:
    service = sys.argv[1] if len(sys.argv) > 1 else "quiz"
    if service not in SERVICES:
        sys.exit(f"서비스 이름은 {', '.join(SERVICES)} 중 하나입니다.")
    folder, name = SERVICES[service]
    token = os.environ.get("CLOUDFLARE_API_TOKEN")
    if not token:
        sys.exit("환경변수 CLOUDFLARE_API_TOKEN이 없습니다.")
    build = pathlib.Path(tempfile.mkdtemp())
    try:
        account = deploy.account_id(token)
        modules = collect_modules(build, ROOT / folder)
        print(f"Worker 업로드: 모듈 {len(modules)}개")
        bindings = []
        if service in KV_SERVICES:
            space = kv_namespace(account, token, name)
            bindings.append({"type": "kv_namespace", "name": KV_SERVICES[service], "namespace_id": space})
        upload_worker(account, token, name, modules, bindings)
        bind_pages(account, token, name)
        result = deploy.deploy(ROOT / "proxy", name, token)
    except (deploy.ApiError, OSError, subprocess.CalledProcessError) as e:
        sys.exit(f"배포 실패: {e}")
    finally:
        shutil.rmtree(build, ignore_errors=True)
    print(f"배포 완료: {result['site']}")


if __name__ == "__main__":
    main()
