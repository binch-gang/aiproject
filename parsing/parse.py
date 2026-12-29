"""사용법: python parsing/parse.py <pymupdf4llm|markitdown|docling> <PDF 파일>"""
import sys, time, pathlib
here = pathlib.Path(__file__).parent
pdf, out = sys.argv[2], here / "results"
which = sys.argv[1]
t = time.time()
if which == "pymupdf4llm":
    import pymupdf4llm
    text = pymupdf4llm.to_markdown(pdf)
elif which == "markitdown":
    from markitdown import MarkItDown
    text = MarkItDown().convert(pdf).text_content
else:
    from docling.document_converter import DocumentConverter
    text = DocumentConverter().convert(pdf).document.export_to_markdown()
(out / f"{which}.md").write_text(text, encoding="utf-8")
print(which, f"{time.time()-t:.1f}s", len(text), "chars")
