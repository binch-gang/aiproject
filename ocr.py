"""이미지 파일을 Claude Haiku 5.5로 OCR해서 출력한다.

사용법: python ocr.py <이미지 파일>
"""

import base64
import mimetypes
import os
import sys

import anthropic

MODEL = "claude-haiku-5-5"
PROMPT = (
    "이 이미지에 있는 모든 글자를 위에서 아래 순서로 그대로 옮겨 적어 주세요. "
    "줄바꿈을 유지하고, 오타를 고치거나 요약하지 마세요. "
    "바코드 아래 숫자도 포함하세요. 옮겨 적은 글만 출력하세요."
)
MEDIA_TYPES = {"image/jpeg", "image/png", "image/gif", "image/webp"}


def main() -> None:
    if len(sys.argv) != 2:
        sys.exit("사용법: python ocr.py <이미지 파일>")
    path = sys.argv[1]
    media_type = mimetypes.guess_type(path)[0]
    if media_type not in MEDIA_TYPES:
        sys.exit("지원 형식: jpg, png, gif, webp")
    api_key = os.environ.get("MY_ANTHROPHIC_API_KEY")
    if not api_key:
        sys.exit("환경변수 MY_ANTHROPHIC_API_KEY가 없습니다.")

    with open(path, "rb") as f:
        data = base64.standard_b64encode(f.read()).decode("ascii")

    client = anthropic.Anthropic(api_key=api_key)
    response = client.messages.create(
        model=MODEL,
        max_tokens=16000,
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

    for block in response.content:
        if block.type == "text":
            print(block.text)

    print(
        f"model={response.model} stop_reason={response.stop_reason} "
        f"input_tokens={response.usage.input_tokens} "
        f"output_tokens={response.usage.output_tokens}",
        file=sys.stderr,
    )
    if response.stop_reason != "end_turn":
        sys.exit("응답이 정상 종료되지 않아 결과가 불완전할 수 있습니다.")


if __name__ == "__main__":
    main()
