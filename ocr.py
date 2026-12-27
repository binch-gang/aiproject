"""이미지에서 전성분만 Claude Haiku 5.5로 추출해 JSON으로 출력한다.

사용법: python ocr.py <이미지 파일>
"""

import base64
import json
import mimetypes
import os
import sys

import anthropic

MODEL = "claude-haiku-5-5"
PROMPT = (
    "이 이미지에서 전성분 항목만 추출하세요. 성분 하나를 배열의 원소 하나로 하고, "
    "이미지에 적힌 순서와 표기를 그대로 유지하세요. "
    "'1,2-헥산다이올'처럼 성분명 안의 쉼표에서는 나누지 말고, "
    "'(45 ppm)' 같은 함량 표시는 해당 성분에 붙여 두세요. "
    "줄바꿈으로 나뉜 성분명은 하나로 이으세요. "
    "사용 시 주의사항 등 전성분이 아닌 글은 제외하세요."
)
SCHEMA = {
    "type": "object",
    "properties": {"ingredients": {"type": "array", "items": {"type": "string"}}},
    "required": ["ingredients"],
    "additionalProperties": False,
}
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
        output_config={"format": {"type": "json_schema", "schema": SCHEMA}},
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

    print(
        f"model={response.model} stop_reason={response.stop_reason} "
        f"input_tokens={response.usage.input_tokens} "
        f"output_tokens={response.usage.output_tokens}",
        file=sys.stderr,
    )
    if response.stop_reason != "end_turn":
        sys.exit("응답이 정상 종료되지 않아 결과를 출력하지 않습니다.")

    text = "".join(b.text for b in response.content if b.type == "text")
    print(json.dumps(json.loads(text), ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
