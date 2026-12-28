"""평가셋을 버전별로 실행해 자동 채점하고 CSV·Excel로 저장한다.

사용법: python -m modops.evaluate [--split dev|holdout] [--versions v0,v1] [--out modops/results]
"""

import argparse
import asyncio
import csv
import json
import pathlib
import sys
from concurrent.futures import ThreadPoolExecutor

from . import core, llm, pipeline

HERE = pathlib.Path(__file__).resolve().parent
METRICS = ["type", "game_id", "target", "verdict", "completeness", "priority", "lookup"]
_shared = llm.LLM()


def expected_tools(out: dict) -> set:
    """추출 결과에 따라 불러야 하는 함수."""
    names = {"get_game_record"} if out["game_id"] else set()
    return names | ({"get_game_rules", "get_report_history"} if out["target"] else set())


def grade(case: dict, out: dict) -> dict:
    gold = case["gold"]
    want, _ = core.final_priority({"priority": gold["priority"], "verdict": gold["verdict"]},
                                  {"history": core.run_tool("get_report_history", {"target": gold["target"]})})
    marks = {k: out[k] == gold[k] for k in ("type", "game_id", "target", "verdict", "completeness")}
    marks["priority"] = out["priority"] == want
    marks["lookup"] = set(out["tools_called"]) == expected_tools(out)
    return marks


def one(case: dict, version: str) -> dict:
    try:
        out = asyncio.run(pipeline.run(case["text"], version, _shared))
    except Exception as e:
        print(f"{version} {case['id']} 실패: {e}", file=sys.stderr)
        return {"id": case["id"], "version": version, "split": case["split"], "error": str(e)}
    calls = out["calls"]
    return {"id": case["id"], "version": version, "split": case["split"], "note": case["note"], "text": case["text"],
            "out": {k: out[k] for k in ("type", "game_id", "target", "verdict", "completeness", "priority", "reason", "tools_called")},
            "gold": case["gold"], "marks": grade(case, out), "calls": len(calls), "via": calls[0]["via"],
            **{k: sum(c[k] for c in calls) for k in ("seconds", "input_tokens", "output_tokens", "cache_read", "cache_write", "cost_usd")}}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--split", default="dev")
    parser.add_argument("--versions", default=",".join(core.VERSIONS))
    parser.add_argument("--out", default=str(HERE / "results"))
    args = parser.parse_args()
    cases = [c for c in json.loads((HERE / "evalset.json").read_text(encoding="utf-8")) if c["split"] == args.split]
    folder = pathlib.Path(args.out)
    folder.mkdir(exist_ok=True)
    for version in args.versions.split(","):
        with ThreadPoolExecutor(6) as pool:
            rows = list(pool.map(lambda c: one(c, version), cases))
        (folder / f"{args.split}_{version}.json").write_text(json.dumps(rows, ensure_ascii=False, indent=1), encoding="utf-8")
        done = [r for r in rows if "marks" in r]
        print(version, f"{len(done)}/{len(cases)}", {m: sum(r["marks"][m] for r in done) for m in METRICS}, flush=True)
    export(folder)


def export(folder: pathlib.Path):
    """저장된 실행 결과 전부를 요약 CSV, 상세 CSV, Excel로 만든다."""
    from openpyxl import Workbook
    from openpyxl.styles import Font, PatternFill

    summary, detail = [], []
    for path in sorted(folder.glob("*_v*.json")):
        split, version = path.stem.split("_")
        rows = json.loads(path.read_text(encoding="utf-8"))
        done = [r for r in rows if "marks" in r]
        n = len(done)
        summary.append({"split": split, "version": version, "change": core.VERSIONS[version][1], "cases": n, "failed": len(rows) - n,
                        **{m: round(sum(r["marks"][m] for r in done) / n, 3) for m in METRICS},
                        "all_correct": round(sum(all(r["marks"].values()) for r in done) / n, 3),
                        "seconds_per_report": round(sum(r["seconds"] for r in done) / n, 2),
                        "usd_per_1000_reports": round(sum(r["cost_usd"] for r in done) / n * 1000, 3),
                        "calls_per_report": round(sum(r["calls"] for r in done) / n, 1),
                        "cache_read_tokens": sum(r["cache_read"] for r in done), "via": done[0]["via"]})
        for r in done:
            detail.append({"split": split, "version": version, "id": r["id"], "note": r["note"], "text": r["text"],
                           **{f"gold_{k}": v for k, v in r["gold"].items()},
                           **{f"out_{k}": ", ".join(v) if isinstance(v, list) else v for k, v in r["out"].items()},
                           **{f"ok_{m}": int(r["marks"][m]) for m in METRICS},
                           "seconds": round(r["seconds"], 2), "cost_usd": round(r["cost_usd"], 6)})
    book = Workbook()
    for title, table, name in (("요약(개선 이력)", summary, "summary.csv"), ("상세", detail, "detail.csv")):
        with open(folder / name, "w", newline="", encoding="utf-8-sig") as f:
            writer = csv.DictWriter(f, fieldnames=list(table[0]))
            writer.writeheader()
            writer.writerows(table)
        sheet = book.active if title.startswith("요약") else book.create_sheet()
        sheet.title = title
        sheet.append(list(table[0]))
        for row in table:
            sheet.append([("'" + v) if isinstance(v, str) and v.startswith(("=", "+", "-", "@")) else v for v in row.values()])
        for cell in sheet[1]:
            cell.font, cell.fill = Font(bold=True), PatternFill("solid", fgColor="DDEBF7")
        sheet.freeze_panes = "A2"
        for column in sheet.columns:
            sheet.column_dimensions[column[0].column_letter].width = min(max(len(str(column[0].value)) + 2, 10), 40)
    book.save(folder / "evaluation.xlsx")


if __name__ == "__main__":
    main()
