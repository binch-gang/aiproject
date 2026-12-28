"""신고 분류·추출·조회·스코어링의 규칙. 모델 호출은 없다."""

import json
import pathlib
import re

HERE = pathlib.Path(__file__).resolve().parent
DATA = json.loads((HERE / "data.json").read_text(encoding="utf-8"))
MODEL = "claude-haiku-5-5"
TYPES = ["blocker", "bug", "balance", "usability", "text", "suggestion"]
VERDICTS = ["expected", "possible_bug", "unverifiable"]
TARGETS = list(DATA["catalog"])

# 개선 실험: 앞 버전에 한 가지씩만 더한다.
FEATURES = ["rules", "fewshot", "abstain", "cot", "review", "target", "boundary"]
VERSIONS = {
    "v0": ([], "Baseline: 작업 지시만"),
    "v1": (["rules"], "+ 유형 정의·추출 규칙·루브릭"),
    "v2": (["rules", "fewshot"], "+ Few-shot 예시"),
    "v3": (["rules", "fewshot", "abstain"], "+ 정보 부족 시 답변 보류"),
    "v4": (["rules", "fewshot", "abstain", "cot"], "+ CoT 중간 판단"),
    "v5": (["rules", "fewshot", "abstain", "cot", "review"], "+ 루브릭 검토 호출"),
    "v6": (["rules", "fewshot", "abstain", "cot", "target"], "v4 + 대상 고르기 규칙 (v5 검토 호출은 제외)"),
    "v7": (["rules", "fewshot", "abstain", "cot", "target", "boundary"], "+ 우선순위 3·4 경계 명시"),
}


def md(name: str) -> str:
    return (HERE / f"{name}.md" if not (HERE / "prompts").is_dir() else HERE / "prompts" / f"{name}.md").read_text(encoding="utf-8").strip()


def system_prompt() -> str:
    """모든 호출이 같은 앞부분을 쓴다(prefix cache)."""
    catalog = "\n".join(f"- {k}: {v['name']}" for k, v in DATA["catalog"].items())
    return md("system").replace("{{catalog}}", catalog)


def _object(properties: dict) -> dict:
    return {"type": "object", "properties": properties, "required": list(properties), "additionalProperties": False}


def _nullable(schema: dict) -> dict:
    return {"anyOf": [schema, {"type": "null"}]}


CLASSIFY_SCHEMA = _object({"type": {"type": "string", "enum": TYPES}})
EXTRACT_SCHEMA = _object({
    "game_id": _nullable({"type": "string"}),
    "target": _nullable({"type": "string", "enum": TARGETS}),
    "summary": _nullable({"type": "string"}),
})


def score_schema(cot: bool) -> dict:
    checks = {"checks": _object({k: {"type": "boolean"} for k in ["specific", "target_known", "record_found", "rule_says_normal"]})} if cot else {}
    return _object({**checks, "verdict": {"type": "string", "enum": VERDICTS},
                    "completeness": {"type": "integer", "enum": [0, 1, 2]},
                    "priority": {"type": "integer", "enum": [1, 2, 3, 4]},
                    "reason": {"type": "string"}})


def review_schema(cot: bool) -> dict:
    item = _object({"item": {"type": "string", "enum": ["verdict", "completeness", "priority"]},
                    "pass": {"type": "boolean"}, "note": {"type": "string"}})
    return _object({"review": {"type": "array", "items": item}, **score_schema(cot)["properties"]})


def _tool(name: str, description: str, key: str, value: dict) -> dict:
    return {"name": name, "description": description, "strict": True, "input_schema": _object({key: value})}


TOOLS = [
    _tool("get_game_record", "게임 ID로 플레이 기록을 조회한다.", "game_id", {"type": "string"}),
    _tool("get_report_history", "신고 대상의 과거 신고 건수와 대표 내용을 조회한다.", "target", {"type": "string", "enum": TARGETS}),
    _tool("get_game_rules", "신고 대상이 게임에서 원래 어떻게 동작하는지 조회한다.", "target", {"type": "string", "enum": TARGETS}),
]


def run_tool(name: str, args: dict, records: dict | None = None) -> dict:
    """더미 DB 조회. records는 게임이 접수와 함께 보낸 실제 기록이다."""
    if name == "get_game_record":
        key = str(args.get("game_id", ""))
        record = {**DATA["records"], **(records or {})}.get(key)
        return {"found": True, **record} if record else {"found": False}
    if name == "get_report_history":
        return DATA["history"].get(args.get("target"), {"count": 0, "examples": []})
    if name == "get_game_rules":
        item = DATA["catalog"].get(args.get("target"))
        return {"found": True, **item} if item else {"found": False}
    return {"error": "없는 함수"}


def build_prompt(task: str, text: str, features: list[str], extra: dict | None = None) -> str:
    """Markdown 템플릿을 조립한다. 고정 지시가 앞, 요청마다 바뀌는 자료가 뒤에 온다."""
    parts = [md(task)]
    if "rules" in features and task in ("classify", "extract", "score"):
        parts.append(md(f"{task}_rules"))
    if "fewshot" in features and task in ("classify", "extract"):
        parts.append(md(f"{task}_fewshot"))
    if "target" in features and task == "extract":
        parts.append(md("extract_target"))
    if "boundary" in features and task == "score":
        parts.append(md("score_priority"))
    if "abstain" in features and task in ("extract", "score"):
        parts.append(md("abstain"))
    if "cot" in features and task == "score":
        parts.append(md("cot"))
    for tag, value in (extra or {}).items():
        parts.append(f"<{tag}>\n{json.dumps(value, ensure_ascii=False)}\n</{tag}>")
    parts.append(f"<신고>\n{text}\n</신고>")
    return "\n\n".join(parts)


def review_prompt(text: str, draft: dict, facts: dict) -> str:
    return "\n\n".join([
        md("review").replace("{{rubric}}", md("score_rules")),
        f"<조회사실>\n{json.dumps(facts, ensure_ascii=False)}\n</조회사실>",
        f"<초안>\n{json.dumps(draft, ensure_ascii=False)}\n</초안>",
        f"<신고>\n{text}\n</신고>",
    ])


def clean_extract(extracted: dict) -> dict:
    """코드 검증: 형식이 틀린 game_id는 버린다."""
    game_id = extracted.get("game_id")
    if not (isinstance(game_id, str) and re.fullmatch(r"GS-\d{4}", game_id)):
        game_id = None
    return {**extracted, "game_id": game_id}


def final_priority(score: dict, facts: dict) -> tuple[int, bool]:
    """같은 대상 신고가 3건 이상이면 한 단계 올린다. 정상 동작과 제안(4)은 올리지 않는다."""
    priority = score["priority"]
    repeated = (facts.get("history") or {}).get("count", 0) >= 3
    if repeated and score["verdict"] != "expected" and priority in (2, 3):
        return priority - 1, True
    return priority, False
