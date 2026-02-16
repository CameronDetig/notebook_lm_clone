"""
Gradio UI building blocks (spec 09).

Builds the full Blocks application and wires callbacks to the
storage service and pipeline layers.
"""

import os
import re

import gradio as gr

from pipeline.chat import chat as chat_pipeline
from pipeline.ingestion import ingest_file, ingest_url
from pipeline.podcasts import generate_podcast
from pipeline.quizzes import generate_quiz
from pipeline.reports import generate_report
from storage.service import StorageService


def _get_username(profile: gr.OAuthProfile | None) -> str | None:
    """Extract username from OAuth profile, or fall back to DEV_USERNAME."""
    if profile is not None:
        return profile.username
    return os.environ.get("DEV_USERNAME")


def build_ui(storage: StorageService, embedding_model, llm) -> gr.Blocks:
    """Build and return the full Gradio Blocks application."""

    # ------------------------------------------------------------------
    # Helpers
    # ------------------------------------------------------------------

    def _notebook_choices(username: str) -> list[tuple[str, str]]:
        notebooks = storage.list_notebooks(username)
        return [(nb.name, nb.id) for nb in notebooks]

    def _format_sources(username: str, notebook_id: str) -> list[list[str]]:
        uploads = storage.list_uploads(username, notebook_id)
        sources = storage.list_sources(username, notebook_id)
        # Show uploads as-is, plus sources without a matching upload (e.g. URLs)
        upload_stems = {os.path.splitext(f)[0] for f in uploads}
        extra = [f for f in sources if os.path.splitext(f)[0] not in upload_stems]
        all_names = sorted(uploads + extra)
        return [[f] for f in all_names] if all_names else []

    def _chunks_to_md(chunks: list[dict]) -> str:
        """Format retrieved chunks as a collapsible Sources dropdown."""
        if not chunks:
            return ""
        md = "\n\n<details><summary>Sources</summary>\n\n"
        for c in chunks:
            text = c.get("text", "")
            if len(text) > 300:
                text = text[:300] + "..."
            md += (
                f"**[{c['id']}]** {c.get('source_name', '?')} "
                f"({c.get('loc', '?')})\n"
                f"> {text}\n\n"
            )
        md += "</details>"
        return md

    def _format_chat(username: str, notebook_id: str) -> list[dict]:
        messages = storage.load_chat_history(username, notebook_id)
        history: list[dict] = []
        for msg in messages:
            entry = {"role": msg["role"], "content": msg["content"]}
            if msg["role"] == "assistant" and msg.get("chunks"):
                entry["content"] += _chunks_to_md(msg["chunks"])
            history.append(entry)
        return history

    def _artifact_rows(username: str, notebook_id: str, kind: str) -> list[list[str]]:
        files = storage.list_artifacts(username, notebook_id, kind)
        return [[f] for f in sorted(files, reverse=True)] if files else []

    def _collapse_transcript(content: str) -> str:
        """Wrap podcast transcript in a collapsible <details> block."""
        if not content:
            return ""
        return (
            "<details><summary>Show Transcript</summary>\n\n"
            + content
            + "\n\n</details>"
        )

    def _hide_answer_key(content: str) -> str:
        """Wrap the Answer Key section in a collapsible <details> block."""
        match = re.search(r'#{2,3}\s*Answer\s*Key', content, re.IGNORECASE)
        if match:
            before = content[:match.start()].rstrip()
            answer_section = content[match.start():]
            return (
                before
                + "\n\n<details><summary>Show Answer Key</summary>\n\n"
                + answer_section
                + "\n\n</details>"
            )
        return content

    # ------------------------------------------------------------------
    # Layout
    # ------------------------------------------------------------------

    with gr.Blocks(title="NotebookLM Clone", theme=gr.themes.Soft()) as demo:
        active_nb_id = gr.State(value=None)

        # Header
        with gr.Row(equal_height=True):
            gr.Markdown("# NotebookLM Clone")
            username_display = gr.Markdown("")
            login_btn = gr.LoginButton(size="sm")

        # Login prompt
        login_prompt = gr.Markdown(
            "### Please log in with your Hugging Face account to get started.",
            visible=True,
        )

        # Main app area
        with gr.Row(visible=False) as main_area:
            # ---- Sidebar ----
            with gr.Column(scale=1, min_width=250):
                gr.Markdown("### Notebooks")
                notebook_dd = gr.Dropdown(
                    label="Select Notebook",
                    choices=[],
                    interactive=True,
                )
                with gr.Row():
                    new_nb_name = gr.Textbox(
                        placeholder="New notebook name",
                        show_label=False,
                        scale=3,
                    )
                    create_nb_btn = gr.Button("+ New", scale=1, variant="primary", size="sm")

                with gr.Accordion("Manage Notebook", open=False):
                    rename_input = gr.Textbox(label="Rename to")
                    rename_btn = gr.Button("Rename", size="sm")
                    delete_btn = gr.Button("Delete Notebook", variant="stop", size="sm")

                gr.Markdown("---")
                source_list = gr.Dataframe(
                    headers=["Ingested Sources"],
                    datatype=["str"],
                    interactive=False,
                    row_count=(0, "dynamic"),
                )

            # ---- Main content ----
            with gr.Column(scale=3):
                with gr.Tabs():
                    # === Sources ===
                    with gr.Tab("Sources"):
                        gr.Markdown("#### Upload Documents")
                        file_upload = gr.File(
                            label="Upload PDF, PPTX, or TXT",
                            file_types=[".pdf", ".pptx", ".txt"],
                            type="filepath",
                        )
                        upload_status = gr.Markdown("")

                        gr.Markdown("#### Ingest URL")
                        with gr.Row():
                            url_input = gr.Textbox(
                                placeholder="https://example.com/article",
                                show_label=False,
                                scale=4,
                            )
                            url_btn = gr.Button("Ingest URL", scale=1)
                        url_status = gr.Markdown("")

                    # === Chat ===
                    with gr.Tab("Chat"):
                        chatbot = gr.Chatbot(
                            label="Chat",
                            type="messages",
                            height=400,
                        )
                        with gr.Row():
                            chat_input = gr.Textbox(
                                placeholder="Ask a question about your sources...",
                                show_label=False,
                                scale=5,
                            )
                            send_btn = gr.Button("Send", scale=1, variant="primary")

                    # === Artifacts ===
                    with gr.Tab("Artifacts"):
                        with gr.Tabs():
                            with gr.Tab("Reports"):
                                gen_report_btn = gr.Button("Generate Report", variant="primary")
                                report_status = gr.Markdown("")
                                report_list = gr.Dataframe(
                                    headers=["Report Files"],
                                    datatype=["str"],
                                    interactive=False,
                                    row_count=(0, "dynamic"),
                                )
                                report_content = gr.Markdown(
                                    value="", label="Report Content",
                                )
                                report_download = gr.File(label="Download", interactive=False)

                            with gr.Tab("Quizzes"):
                                gen_quiz_btn = gr.Button("Generate Quiz", variant="primary")
                                quiz_status = gr.Markdown("")
                                quiz_list = gr.Dataframe(
                                    headers=["Quiz Files"],
                                    datatype=["str"],
                                    interactive=False,
                                    row_count=(0, "dynamic"),
                                )
                                quiz_content = gr.Markdown(
                                    value="", label="Quiz Content",
                                )
                                quiz_download = gr.File(label="Download", interactive=False)

                            with gr.Tab("Podcasts"):
                                gen_podcast_btn = gr.Button("Generate Podcast", variant="primary")
                                podcast_status = gr.Markdown("")
                                podcast_list = gr.Dataframe(
                                    headers=["Podcast Files"],
                                    datatype=["str"],
                                    interactive=False,
                                    row_count=(0, "dynamic"),
                                )
                                podcast_content = gr.Markdown(
                                    value="", label="Podcast Transcript",
                                )
                                podcast_audio = gr.Audio(label="Play Podcast", interactive=False)
                                podcast_download = gr.File(label="Download File", interactive=False)

        # ==================================================================
        # Callbacks
        # ==================================================================

        # ---- Page load ----

        def on_app_load(profile: gr.OAuthProfile | None):
            username = _get_username(profile)
            if not username:
                return (
                    gr.update(visible=True),
                    gr.update(visible=False),
                    "",
                    gr.update(choices=[], value=None),
                    None,
                    [],
                    [],
                    [], [], [], None,
                    "", "", "",
                )
            storage.ensure_user_dir(username)
            choices = _notebook_choices(username)
            if not choices:
                storage.create_notebook(username, "Notebook 1")
                choices = _notebook_choices(username)
            first_id = choices[0][1] if choices else None
            sources = _format_sources(username, first_id) if first_id else []
            chat_hist = _format_chat(username, first_id) if first_id else []
            reports = _artifact_rows(username, first_id, "reports") if first_id else []
            quizzes = _artifact_rows(username, first_id, "quizzes") if first_id else []
            podcasts = _artifact_rows(username, first_id, "podcasts") if first_id else []
            return (
                gr.update(visible=False),
                gr.update(visible=True),
                f"Logged in as: **{username}**",
                gr.update(choices=choices, value=first_id),
                first_id,
                sources,
                chat_hist,
                reports, quizzes, podcasts, None,
                "", "", "",
            )

        demo.load(
            on_app_load,
            outputs=[
                login_prompt, main_area, username_display,
                notebook_dd, active_nb_id,
                source_list, chatbot,
                report_list, quiz_list, podcast_list, podcast_audio,
                report_content, quiz_content, podcast_content,
            ],
        )

        # ---- Notebook CRUD ----

        def on_create_notebook(name, profile: gr.OAuthProfile | None):
            username = _get_username(profile)
            if not username:
                return gr.update(), None, [], [], [], [], [], None, "", "", ""
            name = (name or "").strip()
            if not name:
                existing = storage.list_notebooks(username)
                name = f"Notebook {len(existing) + 1}"
            nb = storage.create_notebook(username, name)
            choices = _notebook_choices(username)
            return (
                gr.update(choices=choices, value=nb.id), nb.id,
                [], [], [], [], [], None,
                "", "", "",
            )

        create_nb_btn.click(
            on_create_notebook,
            inputs=[new_nb_name],
            outputs=[
                notebook_dd, active_nb_id,
                source_list, chatbot,
                report_list, quiz_list, podcast_list, podcast_audio,
                report_content, quiz_content, podcast_content,
            ],
        )

        def on_select_notebook(nb_id, profile: gr.OAuthProfile | None):
            username = _get_username(profile)
            if not username or not nb_id:
                return None, [], [], [], [], [], None, "", "", ""
            return (
                nb_id,
                _format_sources(username, nb_id),
                _format_chat(username, nb_id),
                _artifact_rows(username, nb_id, "reports"),
                _artifact_rows(username, nb_id, "quizzes"),
                _artifact_rows(username, nb_id, "podcasts"),
                None,
                "", "", "",
            )

        notebook_dd.input(
            on_select_notebook,
            inputs=[notebook_dd],
            outputs=[
                active_nb_id, source_list, chatbot,
                report_list, quiz_list, podcast_list,
                podcast_audio,
                report_content, quiz_content, podcast_content,
            ],
        )

        def on_rename_notebook(new_name, nb_id, profile: gr.OAuthProfile | None):
            username = _get_username(profile)
            if not username or not nb_id or not (new_name or "").strip():
                return gr.update()
            storage.rename_notebook(username, nb_id, new_name.strip())
            choices = _notebook_choices(username)
            return gr.update(choices=choices, value=nb_id)

        rename_btn.click(
            on_rename_notebook,
            inputs=[rename_input, active_nb_id],
            outputs=[notebook_dd],
        )

        def on_delete_notebook(nb_id, profile: gr.OAuthProfile | None):
            username = _get_username(profile)
            if not username or not nb_id:
                return gr.update(), None, [], [], [], [], [], None, "", "", ""
            storage.delete_notebook(username, nb_id)
            choices = _notebook_choices(username)
            new_id = choices[0][1] if choices else None
            return (
                gr.update(choices=choices, value=new_id), new_id,
                [], [], [], [], [], None,
                "", "", "",
            )

        delete_btn.click(
            on_delete_notebook,
            inputs=[active_nb_id],
            outputs=[
                notebook_dd, active_nb_id,
                source_list, chatbot,
                report_list, quiz_list, podcast_list, podcast_audio,
                report_content, quiz_content, podcast_content,
            ],
        )

        # ---- File upload ----

        def on_file_upload(file_path, nb_id, profile: gr.OAuthProfile | None):
            username = _get_username(profile)
            if not username or not nb_id:
                return "Please select a notebook first.", [], gr.update()
            if not file_path:
                return "", [], gr.update()

            filename = os.path.basename(file_path)
            with open(file_path, "rb") as f:
                file_bytes = f.read()

            result = ingest_file(
                username, nb_id, filename, file_bytes, storage, embedding_model,
            )
            sources = _format_sources(username, nb_id)
            if result["status"] == "ok":
                return (
                    f"Ingested **{result['source_name']}** "
                    f"({result['num_chunks']} chunks)",
                    sources,
                    None,
                )
            return f"Error: {result['message']}", sources, None

        file_upload.upload(
            on_file_upload,
            inputs=[file_upload, active_nb_id],
            outputs=[upload_status, source_list, file_upload],
        )

        # ---- URL ingestion ----

        def on_ingest_url(url, nb_id, profile: gr.OAuthProfile | None):
            username = _get_username(profile)
            if not username or not nb_id:
                return "Please select a notebook first.", []
            if not (url or "").strip():
                return "", []

            result = ingest_url(
                username, nb_id, url.strip(), storage, embedding_model,
            )
            sources = _format_sources(username, nb_id)
            if result["status"] == "ok":
                return (
                    f"Ingested **{result['source_name']}** "
                    f"({result['num_chunks']} chunks)",
                    sources,
                )
            return f"Error: {result['message']}", sources

        url_btn.click(
            on_ingest_url,
            inputs=[url_input, active_nb_id],
            outputs=[url_status, source_list],
        )

        # ---- Chat ----

        def on_send_message(message, history, nb_id, profile: gr.OAuthProfile | None):
            username = _get_username(profile)
            if not username or not nb_id:
                return "", history or []
            if not (message or "").strip():
                return "", history or []

            history = list(history or [])
            history.append({"role": "user", "content": message})

            result = chat_pipeline(
                username, nb_id, message, storage, embedding_model, llm,
            )

            if "answer" in result:
                answer = result["answer"]
                answer += _chunks_to_md(result.get("chunks", []))
                history.append({"role": "assistant", "content": answer})
            else:
                history.append({
                    "role": "assistant",
                    "content": f"Error: {result.get('message', 'Unknown error')}",
                })

            return "", history

        send_btn.click(
            on_send_message,
            inputs=[chat_input, chatbot, active_nb_id],
            outputs=[chat_input, chatbot],
        )
        chat_input.submit(
            on_send_message,
            inputs=[chat_input, chatbot, active_nb_id],
            outputs=[chat_input, chatbot],
        )

        # ---- Reports ----

        def on_generate_report(nb_id, profile: gr.OAuthProfile | None):
            username = _get_username(profile)
            if not username or not nb_id:
                return "Please select a notebook first.", [], None, ""
            result = generate_report(username, nb_id, storage, embedding_model, llm)
            rows = _artifact_rows(username, nb_id, "reports")
            if result["status"] == "ok":
                path = str(storage.get_artifact_path(
                    username, nb_id, "reports", result["filename"],
                ))
                content = storage.read_artifact(
                    username, nb_id, "reports", result["filename"],
                ) or ""
                return f"Report generated: **{result['filename']}**", rows, path, content
            return f"Error: {result['message']}", rows, None, ""

        gen_report_btn.click(
            on_generate_report,
            inputs=[active_nb_id],
            outputs=[report_status, report_list, report_download, report_content],
        )

        def on_report_select(evt: gr.SelectData, nb_id, profile: gr.OAuthProfile | None):
            username = _get_username(profile)
            if not username or not nb_id:
                return None, ""
            filename = evt.value
            content = storage.read_artifact(username, nb_id, "reports", filename) or ""
            path = str(storage.get_artifact_path(username, nb_id, "reports", filename))
            return path, content

        report_list.select(
            on_report_select,
            inputs=[active_nb_id],
            outputs=[report_download, report_content],
        )

        # ---- Quizzes ----

        def on_generate_quiz(nb_id, profile: gr.OAuthProfile | None):
            username = _get_username(profile)
            if not username or not nb_id:
                return "Please select a notebook first.", [], None, ""
            result = generate_quiz(username, nb_id, storage, embedding_model, llm)
            rows = _artifact_rows(username, nb_id, "quizzes")
            if result["status"] == "ok":
                path = str(storage.get_artifact_path(
                    username, nb_id, "quizzes", result["filename"],
                ))
                content = storage.read_artifact(
                    username, nb_id, "quizzes", result["filename"],
                ) or ""
                return f"Quiz generated: **{result['filename']}**", rows, path, _hide_answer_key(content)
            return f"Error: {result['message']}", rows, None, ""

        gen_quiz_btn.click(
            on_generate_quiz,
            inputs=[active_nb_id],
            outputs=[quiz_status, quiz_list, quiz_download, quiz_content],
        )

        def on_quiz_select(evt: gr.SelectData, nb_id, profile: gr.OAuthProfile | None):
            username = _get_username(profile)
            if not username or not nb_id:
                return None, ""
            filename = evt.value
            content = storage.read_artifact(username, nb_id, "quizzes", filename) or ""
            path = str(storage.get_artifact_path(username, nb_id, "quizzes", filename))
            return path, _hide_answer_key(content)

        quiz_list.select(
            on_quiz_select,
            inputs=[active_nb_id],
            outputs=[quiz_download, quiz_content],
        )

        # ---- Podcasts ----

        def on_generate_podcast(nb_id, profile: gr.OAuthProfile | None):
            username = _get_username(profile)
            if not username or not nb_id:
                return "Please select a notebook first.", [], "", None, None
            result = generate_podcast(username, nb_id, storage, embedding_model, llm)
            rows = _artifact_rows(username, nb_id, "podcasts")

            if result["status"] == "ok":
                audio_path = str(storage.get_artifact_path(
                    username, nb_id, "podcasts", result["audio_filename"],
                ))
                transcript = storage.read_artifact(
                    username, nb_id, "podcasts", result["script_filename"],
                ) or ""
                return (
                    f"Podcast generated: **{result['script_filename']}**",
                    rows, _collapse_transcript(transcript), audio_path, audio_path,
                )
            elif result["status"] == "partial":
                script_path = str(storage.get_artifact_path(
                    username, nb_id, "podcasts", result["script_filename"],
                ))
                transcript = storage.read_artifact(
                    username, nb_id, "podcasts", result["script_filename"],
                ) or ""
                return (
                    f"Script saved, but audio failed: {result.get('message', '')}",
                    rows, _collapse_transcript(transcript), None, script_path,
                )
            return f"Error: {result['message']}", rows, "", None, None

        gen_podcast_btn.click(
            on_generate_podcast,
            inputs=[active_nb_id],
            outputs=[podcast_status, podcast_list, podcast_content, podcast_audio, podcast_download],
        )

        def on_podcast_select(evt: gr.SelectData, nb_id, profile: gr.OAuthProfile | None):
            username = _get_username(profile)
            if not username or not nb_id:
                return "", None, None
            filename = evt.value
            path = str(storage.get_artifact_path(
                username, nb_id, "podcasts", filename,
            ))
            if filename.endswith(".mp3"):
                return "", path, path
            transcript = storage.read_artifact(username, nb_id, "podcasts", filename) or ""
            return _collapse_transcript(transcript), None, path

        podcast_list.select(
            on_podcast_select,
            inputs=[active_nb_id],
            outputs=[podcast_content, podcast_audio, podcast_download],
        )

    return demo
