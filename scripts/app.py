import gradio as gr 
import ollama

from datastore import ChromaVectorStore

store = ChromaVectorStore()

SYSTEM = "Answer using the supplied context. If it doesn't contain the answer, say so."

#results = store.search(question, n_results= 4)
#context = "\n\n".join(results["documents"][0])


def respond(question,history):
    results = store.search(question, n_results= 4)
    context = "\n\n".join(results["documents"][0])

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