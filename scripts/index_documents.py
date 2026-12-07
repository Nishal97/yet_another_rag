import argparse
import json
from pathlib import Path

from datastore import ChromaVectorStore


def main() -> None:
    parser = argparse.ArgumentParser(description="Index parsed PDF chunks in ChromaDB")
    parser.add_argument(
        "jsonl",
        nargs="?",
        type=Path,
        default=Path("data/processed/processed_text/gita_raw_source_file.jsonl"),
    )
    parser.add_argument("--collection", default="documents")
    parser.add_argument("--persist-directory", default="./chroma_db")
    args = parser.parse_args()

    with args.jsonl.open(encoding="utf-8") as file:
        records = [json.loads(line) for line in file if line.strip()]

    store = ChromaVectorStore(args.collection, args.persist_directory)
    store.upsert_documents(
        documents=[record["text"] for record in records],
        ids=[record["id"] for record in records],
        metadatas=[{"source": record["source"], "page": record["page"]} for record in records],
    )

    print(f"Indexed {len(records)} chunks")
    print(f"Collection count: {store.count()}")


if __name__ == "__main__":
    main()

