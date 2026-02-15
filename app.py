"""
NotebookLM Clone — Gradio app entry point.

Initialises shared singletons (storage, embedding model, LLM) and
launches the Gradio UI defined in ui/components.py.
"""

from dotenv import load_dotenv
load_dotenv()

from langchain_groq import ChatGroq
from sentence_transformers import SentenceTransformer

from config import BASE_DATA_DIR, EMBEDDING_MODEL_NAME, LLM_MODEL_NAME
from storage.service import StorageService
from ui.components import build_ui

# ---------------------------------------------------------------------------
# Singletons (created once at startup, shared across all requests)
# ---------------------------------------------------------------------------

storage = StorageService(base_dir=BASE_DATA_DIR)
embedding_model = SentenceTransformer(EMBEDDING_MODEL_NAME)
llm = ChatGroq(model_name=LLM_MODEL_NAME)

# ---------------------------------------------------------------------------
# Build and expose the Gradio app
# ---------------------------------------------------------------------------

demo = build_ui(storage, embedding_model, llm)
demo.allowed_paths = [BASE_DATA_DIR]

if __name__ == "__main__":
    demo.launch()
