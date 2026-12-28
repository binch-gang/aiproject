"""파싱한 텍스트를 고정 길이와 재귀 분할로 청킹한다. 길이는 글자 수 기준.

사용법: python parsing/chunk.py [입력 파일]  (기본: parsing/results/docling.md)
"""

import json
import pathlib
import sys

from langchain_text_splitters import RecursiveCharacterTextSplitter

SIZE, OVERLAP = 200, 40
HERE = pathlib.Path(__file__).parent


def fixed(text: str) -> list[str]:
    """200자씩 자르고 다음 청크는 160자 뒤에서 시작한다."""
    step = SIZE - OVERLAP
    return [text[i:i + SIZE] for i in range(0, max(len(text) - OVERLAP, 1), step)]


def recursive(text: str) -> list[str]:
    """문단 → 줄 → 띄어쓰기 → 글자 순으로 나눠 200자를 넘지 않게 합친다."""
    splitter = RecursiveCharacterTextSplitter(chunk_size=SIZE, chunk_overlap=OVERLAP,
                                              separators=["\n\n", "\n", " ", ""])
    return splitter.split_text(text)


def locate(text: str, chunks: list[str]) -> list[dict]:
    """각 청크의 원문 위치와 앞 청크와 실제로 겹친 글자 수를 붙인다."""
    rows, start, end = [], -1, 0
    for i, chunk in enumerate(chunks, 1):
        start = text.index(chunk, start + 1)
        rows.append({"id": i, "start": start, "end": start + len(chunk), "length": len(chunk),
                     "overlap": max(end - start, 0), "text": chunk})
        end = start + len(chunk)
    return rows


def main():
    source = pathlib.Path(sys.argv[1]) if len(sys.argv) > 1 else HERE / "results" / "docling.md"
    text = source.read_text(encoding="utf-8")
    out = HERE / "chunks"
    out.mkdir(exist_ok=True)
    for name, split in (("fixed", fixed), ("recursive", recursive)):
        rows = locate(text, split(text))
        (out / f"{name}.json").write_text(json.dumps(rows, ensure_ascii=False, indent=1), encoding="utf-8")
        (out / f"{name}.txt").write_text("".join(
            f"===== 청크 {r['id']} ({r['length']}자, 앞과 {r['overlap']}자 겹침) =====\n{r['text']}\n\n" for r in rows), encoding="utf-8")
        lengths = [r["length"] for r in rows]
        print(f"{name}: {len(rows)}개, 길이 최소 {min(lengths)} 평균 {sum(lengths) / len(rows):.0f} 최대 {max(lengths)}, "
              f"겹침이 있는 청크 {sum(r['overlap'] > 0 for r in rows)}개")


if __name__ == "__main__":
    main()
