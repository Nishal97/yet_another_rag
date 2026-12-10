import argparse
from pathlib import Path
from datastore import ChromaVectorStore


def main() -> None:
    parser = argparse.ArgumentParser(description="Index parsed PDF chunks in ChromaDB")
    parser.add_argument(
        "records",
        nargs="?",
        type=Path,
        default=Path("data/processed/records.json"),
    )
    parser.add_argument("--collection", default="documents")
    parser.add_argument("--persist-directory", default="./chroma_db")
    args = parser.parse_args()

    store = ChromaVectorStore(args.collection, args.persist_directory)
    indexed = store.upsert_records_json(args.records)

    print(f"Indexed {indexed} chunks")
    print(f"Collection count: {store.count()}")


if __name__ == "__main__":
    main()

