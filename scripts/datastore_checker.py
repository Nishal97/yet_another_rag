import chromadb
from collections import Counter

col = chromadb.PersistentClient(path="C:\Users\nisha\Documents\projects\yet_another_rag\chroma_db").get_collection("your_collection")
print(col.count())  # expect ~700

data = col.get(include=["documents", "metadatas"])
expected = [47,72,43,42,29,47,30,28,34,42,55,20,34,27,20,24,28,78]
actual = Counter(m["chapter"] for m in data["metadatas"])  # adjust key names to yours

for ch, n in enumerate(expected, start=1):
    if actual[ch] != n:
        print(f"Chapter {ch}: expected {n}, got {actual[ch]}")