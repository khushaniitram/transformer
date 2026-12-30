"""
Right Panel AI Copilot Widget with Collapsible Arrow, Streaming Text Generation,
Document Upload (PDF, DOCX, XLSX, CSV), Animated Processing Loader, Formula Auditing, and Input Autofill.
"""

import os
import re
import json
import tkinter as tk
from tkinter import ttk, filedialog, messagebox
from typing import Dict, List, Any, Optional

from copilot_engine import QwenCopilotEngine, clean_markdown_artifacts
from doc_analyzer import DocumentAnalyzer, compare_documents


class CopilotPanel(tk.Frame):
    """Collapsible right-side copilot panel for transformer design assistance."""

    def __init__(self, parent, app, theme):
        super().__init__(parent, bg=theme["PANEL_BG"])
        self.app = app
        self.theme = theme
        self.is_open = True
        self.panel_width = 410

        self.engine = QwenCopilotEngine()
        self.doc_analyzer = DocumentAnalyzer()

        # Chat history for multi-turn memory (last 6 exchanges kept)
        self.chat_history: List[Dict[str, str]] = []

        # Track active loading animations
        self._anim_running = False
        self._anim_spinner_idx = 0
        self._spinner_frames = ["⠋", "⠙", "⠹", "⠸", "⠼", "⠴", "⠦", "⠧", "⠇", "⠏"]

        self.last_analyzed_docs: List[Dict[str, Any]] = []

        self._build_ui()
        self._check_engine_status()

    def _build_ui(self):
        # ── Header Bar ─────────────────────────────────────────────────────────
        self.header_frame = tk.Frame(self, bg=self.theme["HEADER_BG"], height=48)
        self.header_frame.pack(fill="x", side="top")
        self.header_frame.pack_propagate(False)

        # Title & Status
        title_box = tk.Frame(self.header_frame, bg=self.theme["HEADER_BG"])
        title_box.pack(side="left", padx=12, pady=8)

        self.title_lbl = tk.Label(
            title_box, text="Copilot",
            bg=self.theme["HEADER_BG"], fg="white",
            font=("Segoe UI", 11, "bold")
        )
        self.title_lbl.pack(anchor="w")

        self.status_lbl = tk.Label(
            title_box, text="● Initializing...",
            bg=self.theme["HEADER_BG"], fg="#fef08a",
            font=("Segoe UI", 8)
        )
        self.status_lbl.pack(anchor="w")

        # Arrow Close Button (▶ collapses copilot to the right)
        self.close_btn = tk.Button(
            self.header_frame, text="▶",
            bg=self.theme["HEADER_BG"], fg="white",
            font=("Segoe UI", 11, "bold"),
            relief="flat", bd=0, padx=8, pady=4,
            cursor="hand2",
            activebackground=self.theme["ACCENT_DARK"],
            activeforeground="white",
            command=self.toggle_panel
        )
        self.close_btn.pack(side="right", padx=(4, 10), pady=8)

        # Groq Cloud AI Button
        self.groq_btn = tk.Button(
            self.header_frame, text="⚡ Groq",
            bg=self.theme["ACCENT"], fg="white",
            font=("Segoe UI", 8, "bold"),
            relief="flat", bd=0, padx=6, pady=3,
            cursor="hand2",
            activebackground=self.theme["ACCENT_DARK"],
            activeforeground="white",
            command=self._show_groq_dialog
        )
        self.groq_btn.pack(side="right", padx=(0, 4), pady=10)

        # ── Chat Feed (Scrollable Canvas) ──────────────────────────────────────
        chat_container = tk.Frame(self, bg=self.theme["BG"])
        chat_container.pack(fill="both", expand=True, padx=4, pady=(8, 4))

        self.canvas = tk.Canvas(chat_container, bg=self.theme["BG"], highlightthickness=0, bd=0)
        self.scrollbar = ttk.Scrollbar(chat_container, orient="vertical", command=self.canvas.yview)
        self.canvas.configure(yscrollcommand=self.scrollbar.set)

        self.scrollbar.pack(side="right", fill="y")
        self.canvas.pack(side="left", fill="both", expand=True)

        self.feed_frame = tk.Frame(self.canvas, bg=self.theme["BG"])
        self.feed_win = self.canvas.create_window((0, 0), window=self.feed_frame, anchor="nw")

        self.feed_frame.bind("<Configure>", lambda e: self._on_feed_configure())
        self.canvas.bind("<Configure>", lambda e: self.canvas.itemconfig(self.feed_win, width=e.width))

        # Universal Smooth Mousewheel Scrolling over the entire Copilot panel
        def _on_panel_mousewheel(e):
            try:
                x, y = self.winfo_pointerxy()
                target = self.winfo_containing(x, y)
                curr = target
                is_inside = False
                while curr is not None:
                    if curr == self:
                        is_inside = True
                        break
                    curr = getattr(curr, "master", None)
                if is_inside:
                    step = -1 if e.delta > 0 else 1
                    self.canvas.yview_scroll(step * 3, "units")
                    return "break"
            except Exception:
                pass

        self.bind_all("<MouseWheel>", _on_panel_mousewheel, add="+")

        # Welcome message
        self._add_assistant_message(
            "Hello! I am your Transformer Engineering Copilot.\n\n"
            "Ask me anything — transformer design, efficiency analysis, general engineering questions, "
            "or upload a document (PDF, DOCX, XLSX, CSV) for formula auditing and spec extraction."
        )

        # ── Document Upload Bar ───────────────────────────────────────────────
        tool_frame = tk.Frame(self, bg=self.theme["PANEL_BG"])
        tool_frame.pack(fill="x", padx=10, pady=(4, 6))

        self.upload_btn = tk.Button(
            tool_frame, text="📎  Upload Document (PDF / DOCX / XLSX / CSV)",
            bg=self.theme["ACCENT"], fg="white",
            font=("Segoe UI", 9, "bold"),
            relief="flat", bd=0, padx=10, pady=6,
            cursor="hand2",
            activebackground=self.theme["ACCENT_DARK"],
            activeforeground="white",
            command=self._on_upload_document
        )
        self.upload_btn.pack(fill="x")

        # ── Input & Send Bar ───────────────────────────────────────────────────
        input_container = tk.Frame(self, bg=self.theme["PANEL_BG"])
        input_container.pack(fill="x", padx=10, pady=(0, 10))

        self.input_entry = ttk.Entry(input_container, font=("Segoe UI", 10))
        self.input_entry.pack(side="left", fill="x", expand=True, padx=(0, 6), ipady=5)
        self.input_entry.bind("<Return>", lambda e: self._on_send_message())

        self.send_btn = tk.Button(
            input_container, text="Send ➤",
            bg=self.theme["ACCENT"], fg="white",
            font=("Segoe UI", 9, "bold"),
            relief="flat", bd=0, padx=12, pady=5,
            cursor="hand2",
            activebackground=self.theme["ACCENT_DARK"],
            activeforeground="white",
            command=self._on_send_message
        )
        self.send_btn.pack(side="right")

    def _on_feed_configure(self):
        self.canvas.configure(scrollregion=self.canvas.bbox("all"))
        self.canvas.yview_moveto(1.0)

    def _check_engine_status(self):
        """Polls engine status to update header badge. Keeps polling until ready or error."""
        if self.engine.has_groq:
            self.status_lbl.config(text="● Groq AI Ready (Qwen 3.8-27B)", fg="#86efac")
            if hasattr(self, "groq_btn"):
                self.groq_btn.config(text="⚡ Groq (Active)")
            return
        elif self.engine.is_ready:
            self.status_lbl.config(text="● Local Qwen Ready", fg="#86efac")
            if hasattr(self, "groq_btn"):
                self.groq_btn.config(text="⚡ Groq")
            return
        elif self.engine.load_error:
            # Show short error — first line only
            short_err = self.engine.load_error.split("\n")[0][:48]
            self.status_lbl.config(text=f"● Error: {short_err}", fg="#fca5a5")
            # Stop polling — permanent error state
        else:
            # Still loading — keep polling every 800ms with animated dots
            dots = getattr(self, "_status_dots", 0)
            dot_str = "." * (dots % 4)
            self.status_lbl.config(text=f"● Loading Model{dot_str}", fg="#fef08a")
            self._status_dots = dots + 1
            self.after(800, self._check_engine_status)

    def _show_groq_dialog(self):
        """Allows user to enter or update their Groq API Key for instant thinking and auditing."""
        win = tk.Toplevel(self.app)
        win.title("Groq Cloud AI Configuration")
        win.geometry("480x280")
        win.transient(self.app)
        win.grab_set()
        win.configure(bg=self.theme["BG"])

        tk.Label(
            win, text="Groq Cloud AI Configuration",
            bg=self.theme["BG"], fg=self.theme["TEXT"],
            font=("Segoe UI", 12, "bold")
        ).pack(anchor="w", padx=16, pady=(16, 4))

        tk.Label(
            win, text="Enter your Groq API Key to enable ultra-fast cloud reasoning (300+ tokens/sec)\nand deep thinking document auditing (DeepSeek-R1 / Llama-3.3 70B).\nIf empty or offline, Copilot uses the local offline Qwen model.",
            bg=self.theme["BG"], fg=self.theme["MUTED"],
            font=("Segoe UI", 8), justify="left"
        ).pack(anchor="w", padx=16, pady=(0, 12))

        entry_frame = tk.Frame(win, bg=self.theme["BG"])
        entry_frame.pack(fill="x", padx=16, pady=4)

        tk.Label(entry_frame, text="GROQ_API_KEY:", bg=self.theme["BG"], fg=self.theme["TEXT"], font=("Segoe UI", 8, "bold")).pack(anchor="w", pady=(0, 2))

        current_k = self.engine.groq_key or ""
        key_var = tk.StringVar(value=current_k)
        key_entry = ttk.Entry(entry_frame, textvariable=key_var, font=("Consolas", 9), show="*")
        key_entry.pack(fill="x", ipady=4)

        show_var = tk.BooleanVar(value=False)
        def _toggle_show():
            key_entry.configure(show="" if show_var.get() else "*")
        tk.Checkbutton(
            entry_frame, text="Show key characters", variable=show_var,
            bg=self.theme["BG"], fg=self.theme["MUTED"],
            font=("Segoe UI", 8), command=_toggle_show, activebackground=self.theme["BG"]
        ).pack(anchor="w", pady=(2, 0))

        btn_box = tk.Frame(win, bg=self.theme["BG"])
        btn_box.pack(fill="x", padx=16, pady=16)

        def _save():
            new_k = key_var.get().strip()
            self.engine.set_groq_api_key(new_k)
            self._check_engine_status()
            win.destroy()
            if new_k:
                messagebox.showinfo("Groq AI Enabled", "Groq Cloud AI is active! Ready for 300+ tokens/sec inference and deep thinking audits.")
            else:
                messagebox.showinfo("Groq AI Disabled", "Reverted to Local Qwen AI model.")

        def _clear():
            key_var.set("")
            self.engine.set_groq_api_key("")
            self._check_engine_status()
            win.destroy()
            messagebox.showinfo("Groq Key Cleared", "Cleared Groq API Key. Reverted to Local Qwen AI.")

        tk.Button(
            btn_box, text="Save Key",
            bg=self.theme["ACCENT"], fg="white",
            font=("Segoe UI", 9, "bold"),
            relief="flat", bd=0, padx=14, pady=5,
            cursor="hand2", command=_save
        ).pack(side="left")

        tk.Button(
            btn_box, text="Clear Key",
            bg="#dc2626", fg="white",
            font=("Segoe UI", 8),
            relief="flat", bd=0, padx=10, pady=5,
            cursor="hand2", command=_clear
        ).pack(side="left", padx=8)

        tk.Button(
            btn_box, text="Cancel",
            bg=self.theme["PANEL_BG"], fg=self.theme["TEXT"],
            font=("Segoe UI", 8),
            relief="flat", bd=0, padx=10, pady=5,
            cursor="hand2", command=win.destroy
        ).pack(side="right")

    def toggle_panel(self):
        """Collapses or expands the copilot panel and switches arrow tab visibility."""
        if self.is_open:
            self.pack_forget()
            self.is_open = False
            # Show the slim outward-pointing arrow button (◀) on the right edge
            if hasattr(self.app, "copilot_tab"):
                self.app.copilot_tab.pack(side="right", fill="y")
        else:
            if hasattr(self.app, "copilot_tab"):
                self.app.copilot_tab.pack_forget()
            if hasattr(self.app, "main_container"):
                self.pack(side="right", fill="y", padx=(1, 0), before=self.app.main_container)
            else:
                self.pack(side="right", fill="y", padx=(1, 0))
            self.is_open = True

    def _on_send_message(self):
        text = self.input_entry.get().strip()
        if not text:
            return

        self.input_entry.delete(0, tk.END)
        self.send_btn.configure(state="disabled")
        self._add_user_message(text)

        # Collect live inputs & performance from app
        current_design = {}
        for k, entry in self.app.entries.items():
            try:
                current_design[k] = float(entry.get())
            except Exception:
                current_design[k] = entry.get()

        perf = getattr(self.app.design_view, "performance", {})

        # Create response bubble — appears INSTANTLY with thinking animation
        bubble = tk.Frame(self.feed_frame, bg=self.theme["PANEL_BG"], relief="flat", bd=0,
                          highlightbackground=self.theme["BORDER"], highlightthickness=1)
        bubble.pack(fill="x", padx=2, pady=4, anchor="w")

        tk.Label(bubble, text="Copilot",
                 bg=self.theme["PANEL_BG"], fg=self.theme["ACCENT"],
                 font=("Segoe UI", 8, "bold")).pack(anchor="w", padx=6, pady=(4, 0))

        content_lbl = tk.Label(bubble, text="",
                                bg=self.theme["PANEL_BG"], fg=self.theme["TEXT"],
                                font=("Segoe UI", 9), wraplength=370, justify="left", anchor="w")
        content_lbl.pack(fill="x", padx=6, pady=(2, 6))

        bubble.bind("<Configure>", lambda e: content_lbl.configure(wraplength=max(e.width - 20, 100)))

        # ── Thinking animation (shows immediately, stops on first real token) ──
        _thinking = [True]
        _spin_idx = [0]
        _SPIN = ["⠋", "⠙", "⠹", "⠸", "⠼", "⠴", "⠦", "⠧", "⠇", "⠏"]

        def _tick_thinking():
            if not _thinking[0]:
                return
            _spin_idx[0] = (_spin_idx[0] + 1) % len(_SPIN)
            content_lbl.configure(text=f"{_SPIN[_spin_idx[0]]}  thinking...")
            self.after(90, _tick_thinking)

        self.after(0, _tick_thinking)
        self.canvas.configure(scrollregion=self.canvas.bbox("all"))
        self.canvas.yview_moveto(1.0)

        # ── Token streaming ───────────────────────────────────────────────────
        accumulated_tokens = []
        _stream_done = [False]

        def _on_token(token: str):
            if _stream_done[0]:
                return
            # CLEAR signal: model finished loading, wipe waiting text
            if "\x00CLEAR\x00" in token:
                _thinking[0] = False
                accumulated_tokens.clear()
                self.after(0, lambda: self._update_stream_label(content_lbl, ""))
                return
            # First real token — kill the thinking animation
            if _thinking[0]:
                _thinking[0] = False
            accumulated_tokens.append(token)
            full_str = "".join(accumulated_tokens).lstrip(". \t")
            # Suppress proposal data block from streaming view in real time
            display_str = re.sub(r"<!--\s*PROPOSAL_DATA:.*", "", full_str, flags=re.DOTALL)
            clean_str = display_str.replace("#", "").replace("***", "").replace("**", "")
            self.after(0, lambda s=clean_str: self._update_stream_label(content_lbl, s))

        def _on_complete(final_text: str, proposal_dict):
            _thinking[0] = False
            _stream_done[0] = True
            clean_final = clean_markdown_artifacts(final_text)
            self.chat_history.append({"role": "user", "content": text})
            self.chat_history.append({"role": "assistant", "content": clean_final})
            if len(self.chat_history) > 12:
                self.chat_history = self.chat_history[-12:]
            self.after(0, lambda: self._finalize_stream_card(bubble, content_lbl, clean_final, proposal_dict))
            self.after(0, lambda: self.send_btn.configure(state="normal"))

        self.engine.stream_chat_response(text, current_design, perf, _on_token, _on_complete, self.chat_history)

    def _update_stream_label(self, label: tk.Label, text: str):
        label.configure(text=text)
        self.canvas.configure(scrollregion=self.canvas.bbox("all"))
        self.canvas.yview_moveto(1.0)

    def _finalize_stream_card(self, bubble: tk.Frame, label: tk.Label, final_text: str, proposal_dict: Optional[Dict[str, str]]):
        label.configure(text=final_text)
        self.canvas.configure(scrollregion=self.canvas.bbox("all"))
        self.canvas.yview_moveto(1.0)

        # If a proposal was generated, attach the Review & Apply button
        if proposal_dict:
            btn_frame = tk.Frame(bubble, bg=self.theme["PANEL_BG"])
            btn_frame.pack(fill="x", padx=6, pady=(2, 8))

            tk.Button(
                btn_frame, text="✔  Review & Apply to Calculator",
                bg=self.theme["ACCENT"], fg="white",
                font=("Segoe UI", 9, "bold"),
                relief="flat", bd=0, padx=10, pady=5,
                cursor="hand2",
                command=lambda p=proposal_dict: self._show_approval_dialog(p, title="Apply Transformer Proposal")
            ).pack(side="left")

    def _add_user_message(self, text: str):
        bubble = tk.Frame(self.feed_frame, bg=self.theme["RESULT_BG"], relief="flat", bd=0, highlightbackground=self.theme["ACCENT"], highlightthickness=1)
        bubble.pack(fill="x", padx=2, pady=4, anchor="e")

        tk.Label(
            bubble, text="👤 You",
            bg=self.theme["RESULT_BG"], fg=self.theme["ACCENT"],
            font=("Segoe UI", 8, "bold")
        ).pack(anchor="w", padx=6, pady=(4, 0))

        u_lbl = tk.Label(
            bubble, text=text,
            bg=self.theme["RESULT_BG"], fg=self.theme["TEXT"],
            font=("Segoe UI", 9), wraplength=370, justify="left", anchor="w"
        )
        u_lbl.pack(fill="x", padx=6, pady=(2, 6))
        bubble.bind("<Configure>", lambda e, l=u_lbl: l.configure(wraplength=max(e.width - 20, 100)))

        self.canvas.configure(scrollregion=self.canvas.bbox("all"))
        self.canvas.yview_moveto(1.0)

    def _add_assistant_message(self, text: str, proposal_dict: Optional[Dict[str, str]] = None):
        clean_text = clean_markdown_artifacts(text)
        bubble = tk.Frame(self.feed_frame, bg=self.theme["PANEL_BG"], relief="flat", bd=0, highlightbackground=self.theme["BORDER"], highlightthickness=1)
        bubble.pack(fill="x", padx=2, pady=4, anchor="w")

        tk.Label(
            bubble, text="Copilot",
            bg=self.theme["PANEL_BG"], fg=self.theme["ACCENT"],
            font=("Segoe UI", 8, "bold")
        ).pack(anchor="w", padx=6, pady=(4, 0))

        a_lbl = tk.Label(
            bubble, text=clean_text,
            bg=self.theme["PANEL_BG"], fg=self.theme["TEXT"],
            font=("Segoe UI", 9), wraplength=370, justify="left", anchor="w"
        )
        a_lbl.pack(fill="x", padx=6, pady=(2, 6))
        bubble.bind("<Configure>", lambda e, l=a_lbl: l.configure(wraplength=max(e.width - 20, 100)))

        if proposal_dict:
            btn_frame = tk.Frame(bubble, bg=self.theme["PANEL_BG"])
            btn_frame.pack(fill="x", padx=8, pady=(2, 8))

            tk.Button(
                btn_frame, text="✔  Review & Apply to Calculator",
                bg=self.theme["ACCENT"], fg="white",
                font=("Segoe UI", 9, "bold"),
                relief="flat", bd=0, padx=10, pady=5,
                cursor="hand2",
                command=lambda p=proposal_dict: self._show_approval_dialog(p, title="Apply Transformer Proposal")
            ).pack(side="left")

        self.canvas.configure(scrollregion=self.canvas.bbox("all"))
        self.canvas.yview_moveto(1.0)

    def _start_loading_animation(self, message: str = "Processing document with AI"):
        """Creates an animated loading card with spinner and progress bar."""
        card = tk.Frame(self.feed_frame, bg=self.theme["PANEL_BG"], relief="groove", bd=1)
        card.pack(fill="x", padx=6, pady=6)

        title_lbl = tk.Label(
            card, text=f"{message} [ ⠋ ]",
            bg=self.theme["PANEL_BG"], fg=self.theme["ACCENT"],
            font=("Segoe UI", 9, "bold")
        )
        title_lbl.pack(anchor="w", padx=10, pady=(8, 4))

        # Indeterminate animated progress bar
        pbar = ttk.Progressbar(card, mode="indeterminate", length=340)
        pbar.pack(fill="x", padx=10, pady=(2, 6))
        pbar.start(15)

        sub_lbl = tk.Label(
            card, text="Extracting specifications, auditing formulas, and checking dependencies...",
            bg=self.theme["PANEL_BG"], fg=self.theme["MUTED"],
            font=("Segoe UI", 8, "italic")
        )
        sub_lbl.pack(anchor="w", padx=10, pady=(0, 8))

        self._anim_running = True
        self._anim_spinner_idx = 0

        def _step_animation():
            if not getattr(self, "_anim_running", False) or not card.winfo_exists():
                return
            self._anim_spinner_idx = (self._anim_spinner_idx + 1) % len(self._spinner_frames)
            frame = self._spinner_frames[self._anim_spinner_idx]
            title_lbl.configure(text=f"{message} [ {frame} ]")
            self.after(90, _step_animation)

        self.after(90, _step_animation)
        self.canvas.configure(scrollregion=self.canvas.bbox("all"))
        self.canvas.yview_moveto(1.0)
        return card, pbar

    def _stop_loading_animation(self, card, pbar):
        self._anim_running = False
        try:
            pbar.stop()
            card.destroy()
        except Exception:
            pass

    def _on_upload_document(self):
        """Allows user to upload PDF, DOCX, XLSX, or CSV documents with a loading animation."""
        file_paths = filedialog.askopenfilenames(
            title="Upload Transformer Engineering Documents",
            filetypes=[
                ("All Supported Engineering Docs", "*.pdf *.docx *.xlsx *.xls *.csv"),
                ("PDF Documents (*.pdf)", "*.pdf"),
                ("Excel Workbooks (*.xlsx, *.xls)", "*.xlsx *.xls"),
                ("Word Documents (*.docx)", "*.docx"),
                ("CSV Data Files (*.csv)", "*.csv"),
            ]
        )
        if not file_paths:
            return

        file_count = len(file_paths)
        load_card, pbar = self._start_loading_animation(f"Processing {file_count} document(s) with AI")
        # Force Tkinter to render the loading card before we start the background task
        self.update_idletasks()
        self.canvas.update_idletasks()

        def _process():
            results = []
            for path in file_paths:
                doc_info = self.doc_analyzer.inspect_file(path)
                if "error" not in doc_info:
                    doc_info["ai_audit"] = self.engine.audit_document_with_ai(doc_info)
                results.append(doc_info)
            multi_doc_comparison = compare_documents(results) if len(results) > 1 else None
            return results, multi_doc_comparison

        def _on_done(res_tuple, err):
            self.after(0, lambda: self._handle_document_analysis(load_card, pbar, res_tuple, err))

        self.engine.queue_task(_process, (), _on_done)

    def _handle_document_analysis(self, load_card, pbar, res_tuple, err):
        self._stop_loading_animation(load_card, pbar)

        if err:
            self._add_assistant_message(f"Error analyzing documents: {err}")
            return

        results, multi_comparison = res_tuple
        self.last_analyzed_docs = results

        for doc in results:
            if "error" in doc:
                self._add_assistant_message(f"Could not process {doc.get('file_name')}: {doc.get('error')}")
                continue

            self._render_document_audit_card(doc)

        if multi_comparison:
            self._render_comparison_card(multi_comparison)

    def _render_document_audit_card(self, doc: Dict[str, Any]):
        """Renders comprehensive document audit card without raw markdown artifacts."""
        f_name = doc.get("file_name", "Document")
        doc_types = doc.get("doc_types", [])
        type_str = " & ".join(doc_types).title()
        specs = doc.get("extracted_specs", {})
        formulas = doc.get("formulas", [])
        findings = doc.get("audit_findings", [])

        card = tk.Frame(self.feed_frame, bg=self.theme["PANEL_BG"], relief="groove", bd=1)
        card.pack(fill="x", padx=6, pady=6)

        # Header
        hdr = tk.Frame(card, bg=self.theme["RESULT_BG"])
        hdr.pack(fill="x")
        tk.Label(
            hdr, text=f"Document Audit: {f_name}",
            bg=self.theme["RESULT_BG"], fg=self.theme["RESULT_FG"],
            font=("Segoe UI", 9, "bold")
        ).pack(side="left", padx=8, pady=4)

        tk.Label(
            hdr, text=f"[{type_str}]",
            bg=self.theme["RESULT_BG"], fg=self.theme["MUTED"],
            font=("Segoe UI", 8)
        ).pack(side="right", padx=8, pady=4)

        # AI Deep Engineering Audit & Thinking Section
        ai_audit = doc.get("ai_audit")
        if ai_audit:
            tk.Label(
                card, text="AI Deep Engineering Audit & Assessment:",
                bg=self.theme["PANEL_BG"], fg=self.theme["ACCENT"],
                font=("Segoe UI", 8, "bold")
            ).pack(anchor="w", padx=8, pady=(6, 2))

            audit_box = tk.Frame(card, bg=self.theme["BG"], relief="flat", bd=0)
            audit_box.pack(fill="x", padx=8, pady=2)

            aud_lbl = tk.Label(
                audit_box, text=ai_audit,
                bg=self.theme["BG"], fg=self.theme["TEXT"],
                font=("Segoe UI", 8), wraplength=350, justify="left", anchor="w"
            )
            aud_lbl.pack(fill="x", padx=6, pady=6)
            audit_box.bind("<Configure>", lambda e, l=aud_lbl: l.configure(wraplength=max(e.width - 16, 100)))

        # 1. Extracted Specifications Section
        if specs:
            tk.Label(
                card, text="Extracted Design Specifications:",
                bg=self.theme["PANEL_BG"], fg=self.theme["TEXT"],
                font=("Segoe UI", 8, "bold")
            ).pack(anchor="w", padx=8, pady=(6, 2))

            tbl_frame = tk.Frame(card, bg=self.theme["BG"])
            tbl_frame.pack(fill="x", padx=8, pady=2)

            spec_proposal = {}
            for k, s in specs.items():
                if not isinstance(s, dict) or "value" not in s:
                    continue
                spec_proposal[k] = str(s["value"])
                row = tk.Frame(tbl_frame, bg=self.theme["BG"])
                row.pack(fill="x", pady=1)
                tk.Label(row, text=f"• {s.get('label', k)}:", bg=self.theme["BG"], fg=self.theme["MUTED"], font=("Segoe UI", 8)).pack(side="left")
                tk.Label(row, text=f"{s['value']} {s.get('unit', '')}", bg=self.theme["BG"], fg=self.theme["TEXT"], font=("Consolas", 8, "bold")).pack(side="left", padx=4)
                src = s.get("source", "")
                if src:
                    tk.Label(row, text=f"({src})", bg=self.theme["BG"], fg=self.theme["MUTED"], font=("Segoe UI", 7)).pack(side="right")

            btn_box = tk.Frame(card, bg=self.theme["PANEL_BG"])
            btn_box.pack(fill="x", padx=8, pady=(4, 6))
            tk.Button(
                btn_box, text=f"✔ Populate Inputs from {f_name}",
                bg=self.theme["ACCENT"], fg="white",
                font=("Segoe UI", 8, "bold"),
                relief="flat", bd=0, padx=8, pady=4,
                cursor="hand2",
                command=lambda p=spec_proposal, fn=f_name: self._show_approval_dialog(p, title=f"Autofill from {fn}")
            ).pack(side="left")

        # 2. Formula & Calculation Audit Section
        if formulas:
            tk.Label(
                card, text=f"Engineering Formulas Audited ({len(formulas)} found):",
                bg=self.theme["PANEL_BG"], fg=self.theme["TEXT"],
                font=("Segoe UI", 8, "bold")
            ).pack(anchor="w", padx=8, pady=(6, 2))

            for f_item in formulas[:4]:
                f_box = tk.Frame(card, bg=self.theme["BG"])
                f_box.pack(fill="x", padx=8, pady=1)
                tk.Label(
                    f_box, text=f"{f_item['sheet']}!{f_item['cell']}: {f_item['formula']}  ➜  {f_item['evaluated_value']}",
                    bg=self.theme["BG"], fg=self.theme["TEXT"],
                    font=("Consolas", 8)
                ).pack(anchor="w", padx=4, pady=2)

        # 3. Audit Findings & Inconsistencies
        if findings:
            tk.Label(
                card, text="Audit Inconsistencies and Warnings:",
                bg=self.theme["PANEL_BG"], fg="#ef4444",
                font=("Segoe UI", 8, "bold")
            ).pack(anchor="w", padx=8, pady=(6, 2))

            for find in findings:
                w_box = tk.Frame(card, bg="#fef2f2" if self.theme["name"] == "light" else "#450a0a")
                w_box.pack(fill="x", padx=8, pady=2)
                tk.Label(
                    w_box, text=f"[{find['severity']}] {find['issue']}",
                    bg=w_box.cget("bg"), fg="#dc2626",
                    font=("Segoe UI", 8, "bold")
                ).pack(anchor="w", padx=6, pady=(3, 0))
                clean_exp = clean_markdown_artifacts(find["explanation"])
                tk.Label(
                    w_box, text=clean_exp,
                    bg=w_box.cget("bg"), fg=self.theme["TEXT"],
                    font=("Segoe UI", 8), wraplength=340, justify="left"
                ).pack(anchor="w", padx=6, pady=(1, 3))

        self.canvas.configure(scrollregion=self.canvas.bbox("all"))
        self.canvas.yview_moveto(1.0)

    def _render_comparison_card(self, comparison: Dict[str, Any]):
        """Renders multi-document conflict analysis card cleanly."""
        card = tk.Frame(self.feed_frame, bg=self.theme["PANEL_BG"], relief="groove", bd=1)
        card.pack(fill="x", padx=6, pady=6)

        hdr = tk.Frame(card, bg=self.theme["RESULT_BG"])
        hdr.pack(fill="x")
        tk.Label(
            hdr, text=f"Multi-Document Cross-Verification ({len(comparison['files_analyzed'])} files)",
            bg=self.theme["RESULT_BG"], fg=self.theme["RESULT_FG"],
            font=("Segoe UI", 9, "bold")
        ).pack(side="left", padx=8, pady=4)

        conflicts = comparison.get("conflicts", [])
        if conflicts:
            tk.Label(
                card, text=f"Conflicting Specifications Detected ({len(conflicts)}):",
                bg=self.theme["PANEL_BG"], fg="#ef4444",
                font=("Segoe UI", 8, "bold")
            ).pack(anchor="w", padx=8, pady=(6, 2))

            for conf in conflicts:
                c_box = tk.Frame(card, bg="#fff1f2" if self.theme["name"] == "light" else "#4c0519")
                c_box.pack(fill="x", padx=8, pady=2)
                tk.Label(
                    c_box, text=f"• Discrepancy in {conf['label']}:",
                    bg=c_box.cget("bg"), fg="#e11d48",
                    font=("Segoe UI", 8, "bold")
                ).pack(anchor="w", padx=6, pady=(2, 0))
                tk.Label(
                    c_box, text=conf["details"],
                    bg=c_box.cget("bg"), fg=self.theme["TEXT"],
                    font=("Segoe UI", 8), wraplength=340, justify="left"
                ).pack(anchor="w", padx=6, pady=(1, 4))
        else:
            tk.Label(
                card, text="All matching specifications across documents are consistent.",
                bg=self.theme["PANEL_BG"], fg="#16a34a",
                font=("Segoe UI", 8, "bold")
            ).pack(anchor="w", padx=8, pady=6)

        self.canvas.configure(scrollregion=self.canvas.bbox("all"))
        self.canvas.yview_moveto(1.0)

    def _show_approval_dialog(self, proposal_dict: Dict[str, str], title: str = "Review & Apply Changes"):
        """Displays user approval dialog before modifying calculation inputs."""
        win = tk.Toplevel(self.app)
        win.title(title)
        win.geometry("520x480")
        win.transient(self.app)
        win.grab_set()
        win.configure(bg=self.theme["BG"])

        tk.Label(
            win, text="Review Extracted / Proposed Parameters",
            bg=self.theme["BG"], fg=self.theme["TEXT"],
            font=("Segoe UI", 12, "bold")
        ).pack(anchor="w", padx=16, pady=(12, 4))

        tk.Label(
            win, text="Confirm which parameters to populate into the calculation engine:",
            bg=self.theme["BG"], fg=self.theme["MUTED"],
            font=("Segoe UI", 9)
        ).pack(anchor="w", padx=16, pady=(0, 8))

        table_canvas = tk.Canvas(win, bg=self.theme["PANEL_BG"], highlightthickness=0)
        sb = ttk.Scrollbar(win, orient="vertical", command=table_canvas.yview)
        table_canvas.configure(yscrollcommand=sb.set)

        sb.pack(side="right", fill="y", padx=(0, 16))
        table_canvas.pack(fill="both", expand=True, padx=16)

        inner = tk.Frame(table_canvas, bg=self.theme["PANEL_BG"])
        table_canvas.create_window((0, 0), window=inner, anchor="nw")
        inner.bind("<Configure>", lambda e: table_canvas.configure(scrollregion=table_canvas.bbox("all")))

        h_row = tk.Frame(inner, bg=self.theme["RESULT_BG"])
        h_row.pack(fill="x", pady=(4, 6))
        tk.Label(h_row, text="Apply", bg=self.theme["RESULT_BG"], fg=self.theme["MUTED"], font=("Segoe UI", 8, "bold"), width=6).pack(side="left")
        tk.Label(h_row, text="Parameter", bg=self.theme["RESULT_BG"], fg=self.theme["TEXT"], font=("Segoe UI", 8, "bold"), width=22, anchor="w").pack(side="left")
        tk.Label(h_row, text="Current Value", bg=self.theme["RESULT_BG"], fg=self.theme["MUTED"], font=("Segoe UI", 8, "bold"), width=14).pack(side="left")
        tk.Label(h_row, text="New Value", bg=self.theme["RESULT_BG"], fg=self.theme["ACCENT"], font=("Segoe UI", 8, "bold"), width=14).pack(side="left")

        checkbox_vars = {}
        for key, new_val in proposal_dict.items():
            if key not in self.app.entries:
                continue

            current_val = self.app.entries[key].get()
            var = tk.BooleanVar(value=True)
            checkbox_vars[key] = (var, new_val)

            row = tk.Frame(inner, bg=self.theme["PANEL_BG"])
            row.pack(fill="x", pady=2)

            tk.Checkbutton(row, variable=var, bg=self.theme["PANEL_BG"], activebackground=self.theme["PANEL_BG"]).pack(side="left", padx=4)
            tk.Label(row, text=key, bg=self.theme["PANEL_BG"], fg=self.theme["TEXT"], font=("Consolas", 8), width=22, anchor="w").pack(side="left")
            tk.Label(row, text=str(current_val), bg=self.theme["PANEL_BG"], fg=self.theme["MUTED"], font=("Consolas", 8), width=14).pack(side="left")
            tk.Label(row, text=str(new_val), bg=self.theme["PANEL_BG"], fg=self.theme["ACCENT"], font=("Consolas", 8, "bold"), width=14).pack(side="left")

        btm = tk.Frame(win, bg=self.theme["BG"])
        btm.pack(fill="x", padx=16, pady=12)

        def _apply():
            applied_count = 0
            for k, (var, val) in checkbox_vars.items():
                if var.get() and k in self.app.entries:
                    self.app.entries[k].delete(0, tk.END)
                    self.app.entries[k].insert(0, str(val))
                    applied_count += 1

            self.app._on_calculate()
            win.destroy()
            self._add_assistant_message(f"Successfully updated {applied_count} calculation inputs and recalculated the transformer design figures and performance.")

        tk.Button(
            btm, text="Approve & Apply to Calculator",
            bg=self.theme["ACCENT"], fg="white",
            font=("Segoe UI", 9, "bold"),
            relief="flat", bd=0, padx=14, pady=6,
            cursor="hand2", command=_apply
        ).pack(side="right", padx=(8, 0))

        tk.Button(
            btm, text="Cancel",
            bg=self.theme["PANEL_BG"], fg=self.theme["TEXT"],
            font=("Segoe UI", 9),
            relief="flat", bd=0, padx=12, pady=6,
            cursor="hand2", command=win.destroy
        ).pack(side="right")

    def refresh_theme(self, theme):
        """Updates panel colors when theme is toggled."""
        self.theme = theme
        self.configure(bg=theme["PANEL_BG"])
        self.header_frame.configure(bg=theme["HEADER_BG"])
        self.title_lbl.configure(bg=theme["HEADER_BG"])
        self.status_lbl.configure(bg=theme["HEADER_BG"])
        self.close_btn.configure(bg=theme["HEADER_BG"])
        self.canvas.configure(bg=theme["BG"])
        self.feed_frame.configure(bg=theme["BG"])
        self.upload_btn.configure(bg=theme["ACCENT"], fg="white")
        self.send_btn.configure(bg=theme["ACCENT"], fg="white")
        if hasattr(self, "groq_btn"):
            self.groq_btn.configure(bg=theme["ACCENT"], fg="white", activebackground=theme["ACCENT_DARK"])
