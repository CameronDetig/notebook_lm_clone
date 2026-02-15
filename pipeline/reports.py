"""
Report artifact generation (spec 06).

Generates a structured summary / study guide from the notebook's sources.
"""

import uuid
from datetime import datetime, timezone

from langchain_core.messages import HumanMessage, SystemMessage

from pipeline._retrieval import retrieve_context
from storage.service import StorageService

_SYSTEM_PROMPT = """You are an expert academic writer. Using ONLY the provided source material, \
create a comprehensive study guide / summary report.

Structure your report with:
- A title and brief overview
- Major sections with headings (## Section Title)
- Key concepts, definitions, and important details
- A conclusion or summary

Cite sources throughout using: [Source: <source_name>, <loc>]

Write in clear, accessible Markdown.

Source material:
---
{context}
---"""


def generate_report(
    username: str,
    notebook_id: str,
    storage: StorageService,
    embedding_model,
    llm,
) -> dict:
    """
    Generate a report from the notebook's sources.
    Returns {"status": "ok", "filename": "..."}
    or {"status": "error", "message": "..."}.
    """
    try:
        context, has_sources = retrieve_context(
            username, notebook_id, storage, embedding_model,
        )
        if not has_sources:
            return {"status": "error", "message": "No sources in this notebook."}

        messages = [
            SystemMessage(content=_SYSTEM_PROMPT.format(context=context)),
            HumanMessage(content="Generate the report now."),
        ]
        response = llm.invoke(messages)
        content = response.content

        # Generate unique filename
        ts = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
        uid = uuid.uuid4().hex[:6]
        filename = f"{ts}_{uid}_report.md"

        storage.save_artifact(username, notebook_id, "reports", filename, content)

        return {"status": "ok", "filename": filename}

    except Exception as e:
        return {"status": "error", "message": str(e)}
