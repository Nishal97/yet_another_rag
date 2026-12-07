import ollama
from datastore import ChromaVectorStore

question = input("Please ask question: ")
store = ChromaVectorStore()
results = store.search(question, n_results= 4)

context = "\n\n".join(results["documents"][0])

stream = ollama.chat(
    model="llama3.2",
    messages=[
        {
            "role": "system",
            "content": "Answer using the supplied context. If it doesn't contain the answer, say so.",
        },
        {
            "role": "user",
            "content": f"Context:\n{context}\n\nQuestion: {question}",
        },
    ],
    stream=True,
)

for chunk in stream:
    print(chunk.message.content, end="", flush=True)
print()