"""A small persistent ChromaDB vector store wrapper."""

from __future__ import annotations

import json
from collections.abc import Sequence
from pathlib import Path
from typing import Any
from uuid import uuid4

import chromadb


class ChromaVectorStore:
	"""Store and search text documents using a persistent Chroma collection."""

	def __init__(
		self,
		collection_name: str = "documents",
		persist_directory: str = "./chroma_db",
	) -> None:
		self.client = chromadb.PersistentClient(path=persist_directory)
		self.collection = self.client.get_or_create_collection(name=collection_name)

	def add_documents(
		self,
		documents: Sequence[str],
		metadatas: Sequence[dict[str, Any]] | None = None,
		ids: Sequence[str] | None = None,
	) -> list[str]:
		"""Add documents and return their IDs. Chroma generates embeddings."""
		return self._write_documents(documents, metadatas, ids, replace=False)

	def upsert_records_json(self, records_path: str | Path) -> int:
		"""Load Gita records JSON and upsert each record into the collection."""
		path = Path(records_path)
		with path.open(encoding="utf-8") as file:
			records = json.load(file)

		if not isinstance(records, list):
			raise ValueError(f"{path} must contain a JSON array")

		documents: list[str] = []
		ids: list[str] = []
		metadatas: list[dict[str, Any]] = []

		for index, record in enumerate(records):
			if not isinstance(record, dict):
				raise ValueError(f"record {index} in {path} must be a JSON object")
			if not isinstance(record.get("id"), str):
				raise ValueError(f"record {index} in {path} must have a string id")
			if not isinstance(record.get("document"), str):
				raise ValueError(f"record {index} in {path} must have a string document")

			metadata = record.get("metadata")
			if not isinstance(metadata, dict):
				raise ValueError(f"record {index} in {path} must have an object metadata")

			documents.append(record["document"])
			ids.append(record["id"])
			metadatas.append({
				**metadata,
				"source": str(path),
			})

		self.upsert_documents(documents, metadatas, ids)
		return len(documents)

	def upsert_documents(
		self,
		documents: Sequence[str],
		metadatas: Sequence[dict[str, Any]] | None = None,
		ids: Sequence[str] | None = None,
	) -> list[str]:
		"""Insert documents or replace them when their IDs already exist."""
		return self._write_documents(documents, metadatas, ids, replace=True)

	def _write_documents(
		self,
		documents: Sequence[str],
		metadatas: Sequence[dict[str, Any]] | None,
		ids: Sequence[str] | None,
		replace: bool,
	) -> list[str]:
		if not documents:
			return []
		if metadatas is not None and len(metadatas) != len(documents):
			raise ValueError("metadatas must have the same length as documents")
		if ids is not None and len(ids) != len(documents):
			raise ValueError("ids must have the same length as documents")

		document_ids = list(ids) if ids is not None else [str(uuid4()) for _ in documents]
		write = self.collection.upsert if replace else self.collection.add
		write(
			ids=document_ids,
			documents=list(documents),
			metadatas=list(metadatas) if metadatas is not None else None,
		)
		return document_ids

	def search(
		self,
		query: str,
		n_results: int = 5,
		where: dict[str, Any] | None = None,
	) -> dict[str, Any]:
		"""Return the closest documents, distances, metadata, and IDs."""
		if n_results < 1:
			raise ValueError("n_results must be at least 1")
		return self.collection.query(
			query_texts=[query],
			n_results=n_results,
			where=where,
		)

	def get_record(self, record_id: str) -> dict[str, Any] | None:
		"""Return one record by ID, or None when it is not in the collection."""
		result = self.collection.get(
			ids=[record_id],
			include=["documents", "metadatas"],
		)
		if not result["ids"]:
			return None
		return {
			"id": result["ids"][0],
			"document": result["documents"][0],
			"metadata": result["metadatas"][0],
		}

	def delete(self, ids: Sequence[str]) -> None:
		"""Delete documents by ID."""
		if ids:
			self.collection.delete(ids=list(ids))

	def count(self) -> int:
		"""Return the number of documents in the collection."""
		return self.collection.count()
