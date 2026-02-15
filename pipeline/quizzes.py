"""
Quiz artifact generation (spec 07).

Generates a quiz with multiple choice, short answer, and answer key.
"""

from langchain_core.messages import HumanMessage, SystemMessage

from pipeline._retrieval import retrieve_context
from storage.service import StorageService

_SYSTEM_PROMPT = """You are an expert educator. Using ONLY the provided source material, create \
a study quiz.

Generate:
1. **Multiple Choice** — {num_mc} questions, each with 4 options (A-D) and one correct answer.
2. **Short Answer** — {num_short} questions requiring a 1-3 sentence response.
3. **Answer Key** — For each question, provide the correct answer and cite the source: \
[Source: <source_name>, <loc>]

Format the entire quiz in Markdown.

Source material:
---
{context}
---"""


def generate_quiz(
    username: str,
    notebook_id: str,
    storage: StorageService,
    embedding_model,
    llm,
    num_mc: int = 5,
    num_short: int = 3,
) -> dict:
    """
    Generate a quiz from the notebook's sources.
    Returns {"status": "ok", "filename": "..."}
    or {"status": "error", "message": "..."}.
    """
    try:
        context, has_sources = retrieve_context(
            username, notebook_id, storage, embedding_model,
        )
        if not has_sources:
            return {"status": "error", "message": "No sources in this notebook."}

        prompt = _SYSTEM_PROMPT.format(
            context=context, num_mc=num_mc, num_short=num_short,
        )
        messages = [
            SystemMessage(content=prompt),
            HumanMessage(content="Generate the quiz now."),
        ]
        response = llm.invoke(messages)
        content = response.content

        # Generate sequential filename
        existing = storage.list_artifacts(username, notebook_id, "quizzes")
        n = 1
        for f in existing:
            if f.startswith("quiz_") and f.endswith(".md"):
                try:
                    n = max(n, int(f[len("quiz_"):-len(".md")]) + 1)
                except ValueError:
                    pass
        filename = f"quiz_{n}.md"

        storage.save_artifact(username, notebook_id, "quizzes", filename, content)

        return {"status": "ok", "filename": filename}

    except Exception as e:
        return {"status": "error", "message": str(e)}
