import argparse
import json
import re
from pathlib import Path

from pypdf import PdfReader


def normalize_text(text: str) -> str:
    text = text.replace("\x00", " ")
    text = re.sub(r"[ \t]+", " ", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()


def parse_pdf(pdf_path: Path) -> list[dict[str, object]]:
    reader = PdfReader(str(pdf_path))
    pages = []

    for page_number, page in enumerate(reader.pages, start=1):
        text = normalize_text(page.extract_text() or "")
        if text:
            pages.append(
                {
                    "text": text,
                    "page": page_number,
                    "source": pdf_path.name,
                }
            )

    return pages


def chunk_text(text: str, chunk_size: int = 1000, overlap: int = 200) -> list[str]:
    if chunk_size <= 0:
        raise ValueError("chunk_size must be greater than zero")
    if overlap < 0 or overlap >= chunk_size:
        raise ValueError("overlap must be non-negative and smaller than chunk_size")

    chunks = []
    start = 0
    while start < len(text):
        end = min(start + chunk_size, len(text))
        chunk = text[start:end].strip()
        if chunk:
            chunks.append(chunk)
        if end == len(text):
            break
        start = end - overlap

    return chunks


def prepare_pdf(
    pdf_path: Path,
    output_dir: Path,
    chunk_size: int = 1000,
    overlap: int = 200,
) -> tuple[Path, Path]:
    pages = parse_pdf(pdf_path)
    output_dir.mkdir(parents=True, exist_ok=True)

    stem = pdf_path.stem
    jsonl_path = output_dir / f"{stem}.jsonl"
    text_path = output_dir / f"{stem}.txt"

    records = []
    text_parts = []
    chunk_number = 0

    for page in pages:
        page_text = str(page["text"])
        text_parts.append(f"\n\n--- Page {page['page']} ---\n\n{page_text}")

        for chunk in chunk_text(page_text, chunk_size, overlap):
            chunk_number += 1
            records.append(
                {
                    "id": f"{stem}-chunk-{chunk_number:05d}",
                    "text": chunk,
                    "source": pdf_path.name,
                    "page": page["page"],
                }
            )

    with jsonl_path.open("w", encoding="utf-8") as jsonl_file:
        for record in records:
            jsonl_file.write(json.dumps(record, ensure_ascii=False) + "\n")

    text_path.write_text("".join(text_parts).lstrip(), encoding="utf-8")
    return jsonl_path, text_path


def main() -> None:
    parser = argparse.ArgumentParser(description="Extract and chunk a PDF for indexing")
    parser.add_argument(
        "pdf",
        nargs="?",
        type=Path,
        default=Path("data/raw/bhagavad-gita-in-english-source-file.pdf"),
        help="PDF file to process",
    )
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=Path("data/processed/processed_text"),
        help="Directory for extracted text and JSONL chunks",
    )
    parser.add_argument("--chunk-size", type=int, default=1000)
    parser.add_argument("--overlap", type=int, default=200)
    args = parser.parse_args()

    jsonl_path, text_path = prepare_pdf(
        args.pdf,
        args.output_dir,
        args.chunk_size,
        args.overlap,
    )
    print(f"Extracted text: {text_path}")
    print(f"Index chunks: {jsonl_path}")


if __name__ == "__main__":
    main()