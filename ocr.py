"""Claude Haiku 5.5로 이미지의 글자를 추출한다.

사용법: python ocr.py <이미지 경로>
설치:   pip install anthropic
API 키: MY_ANTHROPIC_API_KEY 또는 ANTHROPIC_API_KEY 환경 변수
"""

import base64
import mimetypes
import os
import sys

import anthropic

MODEL = "claude-haiku-5-5"
MEDIA_TYPES = {"image/jpeg", "image/png", "image/gif", "image/webp"}
PROMPT = (
    "이 이미지의 모든 글자를 OCR로 추출해 주세요. "
    "보이는 그대로 옮기고, 줄바꿈을 유지하며, 번역·교정·요약하지 마세요. "
    "읽을 수 없는 부분은 [판독 불가]로 표시하고, 추출한 텍스트만 출력하세요."
)


def main() -> None:
    if len(sys.argv) != 2:
        sys.exit("사용법: python ocr.py <이미지 경로>")
    path = sys.argv[1]

    mimetypes.add_type("image/webp", ".webp")
    media_type = mimetypes.guess_type(path)[0]
    if media_type not in MEDIA_TYPES:
        sys.exit(f"지원하지 않는 이미지 형식입니다: {path}")

    with open(path, "rb") as f:
        data = base64.standard_b64encode(f.read()).decode("ascii")

    # MY_ANTHROPHIC_API_KEY는 철자가 다르게 등록된 환경 변수도 읽기 위한 것이다.
    api_key = (
        os.environ.get("MY_ANTHROPIC_API_KEY")
        or os.environ.get("MY_ANTHROPHIC_API_KEY")
        or os.environ.get("ANTHROPIC_API_KEY")
    )
    if not api_key:
        sys.exit("API 키가 없습니다. MY_ANTHROPIC_API_KEY 환경 변수를 설정하세요.")
    client = anthropic.Anthropic(api_key=api_key, base_url="https://api.anthropic.com")

    try:
        response = client.messages.create(
            model=MODEL,
            max_tokens=16000,
            output_config={"effort": "low"},
            messages=[
                {
                    "role": "user",
                    "content": [
                        {
                            "type": "image",
                            "source": {"type": "base64", "media_type": media_type, "data": data},
                        },
                        {"type": "text", "text": PROMPT},
                    ],
                }
            ],
        )
    except anthropic.APIStatusError as e:
        sys.exit(f"API 오류 {e.status_code}: {e.message}")
    except anthropic.APIConnectionError as e:
        sys.exit(f"연결 오류: {e}")

    if response.stop_reason == "refusal":
        sys.exit("모델이 요청을 거절했습니다.")

    print("".join(b.text for b in response.content if b.type == "text"))

    if response.stop_reason == "max_tokens":
        print("경고: max_tokens에 도달해 결과가 잘렸습니다.", file=sys.stderr)
    usage = response.usage
    print(
        f"모델: {response.model}, 입력 {usage.input_tokens} 토큰, 출력 {usage.output_tokens} 토큰",
        file=sys.stderr,
    )


if __name__ == "__main__":
    main()
