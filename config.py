"""Shared paths and names. Every script imports these, so they can't drift apart."""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]           # the folder that contains scripts/ and data/
RAW_PDF = ROOT / "data" / "raw" / "gita_raw_source_file.pdf"
RECORDS_PATH = ROOT / "data" / "processed" / "records.json"   # output of gita_ingest.py
DB_PATH = ROOT / "data" / "chroma_db"                          # the Chroma database folder
COLLECTION = "gita"
