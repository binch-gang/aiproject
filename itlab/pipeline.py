"""선택한 기법에 따라 호출 순서를 정한다. call(system, prompt, schema) -> (dict, 경로)."""

try:
    from . import core
except ImportError:  # Worker에서는 최상위 모듈로 올라간다
    import core


async def run(text: str, techniques: list[str], call) -> dict:
    cot = "cot" in techniques
    calls = []

    async def ask(step: str, prompt: str, output: dict) -> dict:
        data, via = await call(core.SYSTEM, prompt, output)
        calls.append({"step": step, "via": via, "prompt": prompt, "output": data})
        return data

    if "decompose" in techniques:
        result, evidence = {}, {}
        for step in ("classify", "extract", "score"):
            previous = dict(result) if step == "score" else None
            data = await ask(step, core.build_prompt(step, text, techniques, previous),
                             core.schema(step, cot))
            evidence.update(data.pop("evidence", {}))
            result.update(data)
        result["evidence"] = evidence
    else:
        result = await ask("all", core.build_prompt("all", text, techniques), core.schema("all", cot))

    review = None
    if "rubric" in techniques:
        data = await ask("review", core.build_review_prompt(text, result), core.review_schema(cot))
        review, result = data["review"], data["result"]

    return {"result": result, "review": review, "calls": calls,
            "evidence_check": core.check_evidence(text, result)}
