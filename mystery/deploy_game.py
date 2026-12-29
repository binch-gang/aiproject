"""게임을 Cloudflare Pages(aiproject-mystery)에 배포한다.

사용법: ACCESS_CODE=... python mystery/deploy_game.py
ACCESS_CODE를 주면 그 코드와 API 키를 서버 비밀값으로 등록한다. 없으면 기존 비밀값을 그대로 둔다.
"""

import os
import pathlib
import secrets
import sys

HERE = pathlib.Path(__file__).parent
sys.path.insert(0, str(HERE.parent))
import deploy  # noqa: E402

PROJECT = "aiproject-mystery"


def main():
    token = os.environ.get("CLOUDFLARE_API_TOKEN") or sys.exit("환경변수 CLOUDFLARE_API_TOKEN이 없습니다.")
    projects = f"/accounts/{deploy.account_id(token)}/pages/projects"
    try:
        deploy.call("GET", f"{projects}/{PROJECT}", token)
    except deploy.ApiError as e:
        if e.status != 404:
            raise
        deploy.call("POST", projects, token, {"name": PROJECT, "production_branch": deploy.BRANCH})
    config = {"compatibility_date": "2026-09-01"}
    code = os.environ.get("ACCESS_CODE")
    if code:
        key = os.environ.get("MY_ANTHROPHIC_API_KEY") or sys.exit("환경변수 MY_ANTHROPHIC_API_KEY가 없습니다.")
        values = {"ACCESS_CODE": code, "MY_ANTHROPHIC_API_KEY": key, "STATE_KEY": secrets.token_hex(32)}
        config["env_vars"] = {n: {"type": "secret_text", "value": v} for n, v in values.items()}
    deploy.call("PATCH", f"{projects}/{PROJECT}", token, {"deployment_configs": {"production": config}})
    print("배포 완료:", deploy.deploy(HERE / "web", PROJECT, token)["site"])


if __name__ == "__main__":
    main()
