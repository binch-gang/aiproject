"""분류 → 추출 → 조회(function calling) → 스코어링 → (검토). llm은 llm.py의 객체."""

try:
    from . import core
except ImportError:  # Worker
    import core

FACT_KEYS = {"get_game_record": "record", "get_report_history": "history", "get_game_rules": "rules"}


async def run(text: str, version: str, llm, records: dict | None = None) -> dict:
    features = core.VERSIONS[version][0]
    system = core.system_prompt()
    calls = []

    async def ask(step, prompt, schema):
        data, meta = await llm.ask(system, prompt, schema)
        calls.append({"step": step, "prompt": prompt, "output": data, **meta})
        return data

    kind = await ask("분류", core.build_prompt("classify", text, features), core.CLASSIFY_SCHEMA)
    extracted = core.clean_extract(await ask("추출", core.build_prompt("extract", text, features), core.EXTRACT_SCHEMA))

    lookup_prompt = core.build_prompt("lookup", text, [], {"추출결과": extracted})
    used, meta = await llm.tools(system, lookup_prompt, core.TOOLS, lambda n, a: core.run_tool(n, a, records))
    calls.append({"step": "조회", "prompt": lookup_prompt, "output": [{"name": u["name"], "input": u["input"]} for u in used], **meta})
    facts = {FACT_KEYS[u["name"]]: u["result"] for u in used if u["name"] in FACT_KEYS}

    cot = "cot" in features
    context = {"추출결과": extracted, "유형": kind["type"], "조회사실": facts}  # 필요한 것만 넘긴다
    score = await ask("스코어링", core.build_prompt("score", text, features, context), core.score_schema(cot))
    review = None
    if "review" in features:
        data = await ask("검토", core.review_prompt(text, score, facts), core.review_schema(cot))
        review, score = data.pop("review"), data

    priority, boosted = core.final_priority(score, facts)
    return {"version": version, "type": kind["type"], **extracted, "facts": facts,
            "tools_called": [u["name"] for u in used], "verdict": score["verdict"],
            "completeness": score["completeness"], "priority": priority, "boosted": boosted,
            "reason": score["reason"], "checks": score.get("checks"), "review": review, "calls": calls}
