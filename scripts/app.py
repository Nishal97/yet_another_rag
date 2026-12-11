import gradio as gr 
import ollama
import re

from datastore import ChromaVectorStore

store = ChromaVectorStore()

SYSTEM = (
    "Answer using the supplied context. Quote or closely paraphrase the requested verse "
    "when it is present. Do not substitute a different verse or a general summary."
)


def extract_verse_reference(question: str) -> tuple[int, int] | None:
    patterns = (
        r"\bchapter\s*(\d{1,2})\s*(?:verse|v\.?|:|\.)\s*(\d{1,3})\b",
        r"\b(\d{1,2})\.(\d{1,3})\b",
        r"\b(\d{1,2})\s*:\s*(\d{1,3})\b",
    )
    for pattern in patterns:
        match = re.search(pattern, question, flags=re.IGNORECASE)
        if match:
            return int(match.group(1)), int(match.group(2))
    return None


def get_context(question: str) -> str:
    reference = extract_verse_reference(question)
    documents: list[str] = []
    seen_ids: set[str] = set()

    if reference:
        chapter, verse = reference
        record = store.get_record(f"{chapter}.{verse}")
        if record:
            seen_ids.add(record["id"])
            documents.append(
                f"[Exact verse {chapter}.{verse}] {record['document']}"
            )

    results = store.search(question, n_results=4)
    for record_id, document in zip(results["ids"][0], results["documents"][0]):
        if record_id not in seen_ids:
            seen_ids.add(record_id)
            documents.append(document)

    return "\n\n".join(documents)

#results = store.search(question, n_results= 4)
#context = "\n\n".join(results["documents"][0])


def respond(question,history):
    context = get_context(question)

    msgs = [{"role":"system","content":SYSTEM}]

    for turn in history:
        content = turn["content"]

        if isinstance(content, list):
            content = "".join(
                block["text"]
                for block in content
                if isinstance(block, dict)
                and block.get("type") == "text"
                and isinstance(block.get("text"), str)
            )

        msgs.append({"role": turn["role"], "content": content})

    msgs.append({
        "role": "user",
        "content": f"Context:\n{context}\n\nQuestion: {question}",
    })

    answer=""
    stream = ollama.chat(
        model="llama3.2",
        messages=msgs,
        stream=True,
    )
    for chunk in stream:
        answer += chunk.message.content
        yield answer

demo = gr.ChatInterface(
    respond,
    title="Bhagavad Gita Q&A",
    description="Ask a question and get an answer grounded in the text.",
    examples=["What is karma yoga?", "What does 2.47 say?", "How should I deal with failure?"],
)

demo.launch(
)