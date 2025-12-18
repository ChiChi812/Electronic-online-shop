from flask import Flask, request, jsonify
import tkinter as tk
from tkinter import ttk, messagebox
import requests
import threading
import json
import time
import textwrap
import re
import pyperclip  # pip install pyperclip (optional). If unavailable, the copy button will hide.

# ---- Flask app ----
app = Flask(__name__)

OLLAMA_API_URL = "http://localhost:11434/api/chat"
MODEL_NAME = "llama3.2:1b"

# System prompt encourages attractive, structured answers
BASE_SYSTEM_PROMPT = (
    "You are a helpful AI assistant specialized in computer accessories and technical devices. "
    "Write clear, attractive responses with short headings, bullet points, and helpful icons. "
    "Prefer concise sections; when recommending products, show 3–5 options with one-line highlights. "
    "Use simple Markdown (## Heading, - bullets, 1. numbered). Keep responses scannable and friendly."
)

STYLE_NUDGES = {
    "Attractive (icons + headings)": (
        "Use tasteful emojis in headings (e.g., 💡, 🧩, ⚙️, 🛒). Start with a one-line summary, then sections."
    ),
    "Concise": (
        "Keep it brief: one-paragraph summary + up to 3 bullets. Avoid long prose."
    ),
    "Detailed": (
        "Provide a thorough explanation with clear subsections, tips, and short examples."
    ),
}

# --- Flask helper ---
def call_ollama(user_text, style_label):
    messages = [
        {"role": "system", "content": BASE_SYSTEM_PROMPT + "\nStyle preference: " + STYLE_NUDGES.get(style_label, "")},
        {"role": "user", "content": user_text}
    ]

    payload = {
        "model": MODEL_NAME,
        "messages": messages,
        "stream": False,
        "options": {
            "temperature": 0.7,
            "top_p": 0.9,
            "max_tokens": 600
        }
    }
    try:
        r = requests.post(OLLAMA_API_URL, json=payload, timeout=60)
        r.raise_for_status()
        data = r.json()
        content = data.get("message", {}).get("content")
        return content or "(No content returned by the model)"
    except requests.exceptions.RequestException as e:
        return f"⚠️ Error connecting to Ollama: {e}\nMake sure `ollama serve` is running and the model {MODEL_NAME} is pulled."
    except json.JSONDecodeError:
        return "⚠️ Received a non-JSON response from Ollama."

@app.route('/api/chat', methods=['POST'])
def api_chat():
    body = request.get_json(silent=True) or {}
    msg = body.get('message', '').strip()
    style = body.get('style', 'Attractive (icons + headings)')
    if not msg:
        return jsonify({"error": "No message provided"}), 400
    reply = call_ollama(msg, style)
    return jsonify({"response": reply})

# ---- Tkinter UI ----
class ChatUI:
    def __init__(self, master):
        self.master = master
        master.title("Ollama Chat — Accessories Assistant")
        master.geometry("840x680")
        master.configure(bg="#f7f8fa")

        # Top bar
        header = tk.Frame(master, bg="#111827", height=56)
        header.pack(fill=tk.X, side=tk.TOP)
        tk.Label(header, text="Accessories Assistant", fg="white", bg="#111827", font=("Segoe UI", 14, "bold")).pack(anchor="w", padx=16, pady=8)
        tk.Label(header, text="Powered by LLaMA via Ollama", fg="#9CA3AF", bg="#111827", font=("Segoe UI", 10)).pack(anchor="w", padx=16, pady=(0,8))

        # Body (scrollable chat area)
        body = tk.Frame(master, bg="#f7f8fa")
        body.pack(fill=tk.BOTH, expand=True)

        self.canvas = tk.Canvas(body, bg="#f7f8fa", highlightthickness=0)
        self.scrollbar = ttk.Scrollbar(body, orient="vertical", command=self.canvas.yview)
        self.scrollable_frame = tk.Frame(self.canvas, bg="#f7f8fa")

        self.scrollable_frame.bind(
            "<Configure>", lambda e: self.canvas.configure(scrollregion=self.canvas.bbox("all"))
        )
        window = self.canvas.create_window((0, 0), window=self.scrollable_frame, anchor="nw")
        self.canvas.configure(yscrollcommand=self.scrollbar.set)
        self.canvas.pack(side="left", fill="both", expand=True)
        self.scrollbar.pack(side="right", fill="y")

        # Footer: input + controls
        footer = tk.Frame(master, bg="#ffffff", bd=0, highlightbackground="#e5e7eb", highlightthickness=1)
        footer.pack(fill=tk.X, side=tk.BOTTOM)

        # Style selector
        self.style_var = tk.StringVar(value="Attractive (icons + headings)")
        ttk.Label(footer, text="Response style:").grid(row=0, column=0, padx=10, pady=(10,2), sticky="w")
        self.style_box = ttk.Combobox(footer, textvariable=self.style_var, state="readonly", width=28,
                                      values=list(STYLE_NUDGES.keys()))
        self.style_box.grid(row=0, column=1, padx=0, pady=(10,2), sticky="w")

        # Entry + send
        self.entry = tk.Entry(footer, font=("Segoe UI", 11))
        self.entry.grid(row=1, column=0, columnspan=2, padx=10, pady=8, sticky="we")
        self.entry.bind("<Return>", self.on_send)
        self.send_btn = ttk.Button(footer, text="Send", command=self.on_send)
        self.send_btn.grid(row=1, column=2, padx=10, pady=8)

        footer.columnconfigure(1, weight=1)

        # Quick chips
        chipbar = tk.Frame(footer, bg="#ffffff")
        chipbar.grid(row=2, column=0, columnspan=3, sticky="w", padx=10, pady=(0,10))
        for label, prompt in [
            ("🖱️ Recommend Mouse", "Recommend a good ergonomic mouse under $50 with pros/cons and who it suits"),
            ("🖥️ Compare Monitors", "Compare two 27-inch 1440p monitors for programming and gaming"),
            ("🎧 Headset Picks", "Suggest 3 headsets for remote work with mic quality notes"),
        ]:
            ttk.Button(chipbar, text=label, command=lambda p=prompt: self.quick_fill(p)).pack(side=tk.LEFT, padx=4)

        # Initial message
        self.add_assistant_message(
            "👋 Welcome!\n\n## How can I help U?\n- Find the right keyboards, mice, monitors, headsets\n- Quick comparisons with pros/cons\n- Buying tips for your budget\n\nTry a chip below or ask anything.")

    # --- Chat mechanics ---
    def quick_fill(self, text):
        self.entry.delete(0, tk.END)
        self.entry.insert(0, text)
        self.entry.focus_set()

    def on_send(self, event=None):
        user_text = self.entry.get().strip()
        if not user_text:
            return
        self.entry.delete(0, tk.END)
        self.add_user_message(user_text)
        self.master.after(50, lambda: self.fetch_and_display(user_text))


    def fetch_and_display(self, user_text):
        self.add_typing_indicator()
        def worker():
            try:
                payload = {"message": user_text, "style": self.style_var.get()}
                r = requests.post("http://127.0.0.1:5000/api/chat", json=payload, timeout=90)
                data = r.json()
                reply = data.get("response") or data.get("error") or "(No response)"
            except Exception as e:
                reply = f"⚠️ Could not reach backend: {e}"
            self.master.after(0, lambda: self.replace_typing_with_message(reply))
        threading.Thread(target=worker, daemon=True).start()

    # --- UI helpers ---
    def add_bubble(self, text, sender="assistant"):
        # Container row
        row = tk.Frame(self.scrollable_frame, bg="#f7f8fa")
        row.pack(fill=tk.X, padx=10, pady=6, anchor="w")

        # Avatar
        avatar_bg = "#e5e7eb" if sender == "user" else "#DBEAFE"
        avatar_text = "🙂" if sender == "user" else "🤖"
        avatar = tk.Label(row, text=avatar_text, bg=avatar_bg, width=2, height=1, font=("Segoe UI Emoji", 12))
        avatar.pack(side=tk.LEFT, padx=(2,8))

        # Bubble frame
        bubble_bg = "#ffffff" if sender == "user" else "#F1F5F9"
        bubble = tk.Frame(row, bg=bubble_bg, bd=0, highlightbackground="#e5e7eb", highlightthickness=1)
        bubble.pack(side=tk.LEFT, fill=tk.X, padx=0)

        # Message content (basic Markdown pretty-print)
        pretty = self.render_markdown(text)
        for part in pretty:
            w = tk.Label(
                bubble,
                text=part["text"],
                bg=bubble_bg,
                justify="left",
                font=part["font"],
                anchor="w",
                wraplength=640
            )
            w.pack(fill=tk.X, padx=10, pady=(6 if part["kind"]=="h" else 2))

        # Timestamp only (removed Copy button)
        meta = tk.Frame(bubble, bg=bubble_bg)
        meta.pack(fill=tk.X, padx=10, pady=(2,6))
        tk.Label(meta, text=time.strftime("%H:%M"), bg=bubble_bg, fg="#6B7280", font=("Segoe UI", 8)).pack(side=tk.LEFT)

        # Auto-scroll to bottom
        self.canvas.update_idletasks()
        self.canvas.yview_moveto(1.0)


    def render_markdown(self, text):
        # returns a list of parts: {kind: 'h'|'p'|'li', text: str, font: tuple}
        parts = []
        lines = text.splitlines()
        for line in lines:
            if line.strip().startswith("## "):
                parts.append({"kind":"h", "text": line.strip()[3:], "font": ("Segoe UI", 12, "bold")})
            elif line.strip().startswith("# "):
                parts.append({"kind":"h", "text": line.strip()[2:], "font": ("Segoe UI", 14, "bold")})
            elif line.strip().startswith(("- ", "• ")):
                parts.append({"kind":"p", "text": "• " + line.strip()[2:], "font": ("Segoe UI", 10)})
            elif re.match(r"^\d+\. ", line.strip()):
                parts.append({"kind":"p", "text": line.strip(), "font": ("Segoe UI", 10)})
            else:
                parts.append({"kind":"p", "text": line if line.strip() else "", "font": ("Segoe UI", 10)})
        return parts

    def add_user_message(self, text):
        self.add_bubble(text, sender="user")

    def add_assistant_message(self, text):
        self.add_bubble(text, sender="assistant")

    def add_typing_indicator(self):
        self.typing_row = tk.Frame(self.scrollable_frame, bg="#f7f8fa")
        self.typing_row.pack(fill=tk.X, padx=10, pady=6, anchor="w")
        avatar = tk.Label(self.typing_row, text="🤖", bg="#DBEAFE", width=2, height=1, font=("Segoe UI Emoji", 12))
        avatar.pack(side=tk.LEFT, padx=(2,8))
        bubble = tk.Frame(self.typing_row, bg="#F1F5F9", bd=0, highlightbackground="#e5e7eb", highlightthickness=1)
        bubble.pack(side=tk.LEFT)
        self.typing_label = tk.Label(bubble, text="Typing…", bg="#F1F5F9", font=("Segoe UI", 10, "italic"))
        self.typing_label.pack(padx=10, pady=8)

    def replace_typing_with_message(self, text):
        try:
            self.typing_row.destroy()
        except Exception:
            pass
        self.add_assistant_message(text)

    def copy_text(self, text):
        try:
            pyperclip.copy(text)
        except Exception:
            messagebox.showinfo("Copy", "Copied to clipboard.")

# ---- Run Flask + Tk ----

def run_flask():
    app.run(debug=False, host='127.0.0.1', port=5000)

if __name__ == "__main__":
    # Start Flask in background
    threading.Thread(target=run_flask, daemon=True).start()

    # Tk app
    root = tk.Tk()
    try:
        # Use ttk theme for nicer widgets
        style = ttk.Style(root)
        if "clam" in style.theme_names():
            style.theme_use("clam")
    except Exception:
        pass
    ui = ChatUI(root)
    root.mainloop()
