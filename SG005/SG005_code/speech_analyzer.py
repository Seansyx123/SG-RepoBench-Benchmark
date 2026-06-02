import os
import torch
import gradio as gr
from transformers import pipeline

# ---------------- Whisper ASR (speech -> text) ----------------
_asr = pipeline(
    task="automatic-speech-recognition",
    model="openai/whisper-base",
    device=0 if torch.cuda.is_available() else -1,
)

# --------------- Summarizer (text -> key points) --------------
# BART is instruction-free and good at general summarization.
_summarizer = pipeline(
    task="summarization",
    model="facebook/bart-large-cnn",
    device=0 if torch.cuda.is_available() else -1,
)

def _bulletize(text: str) -> str:
    # Turn a paragraph-ish summary into quick bullets
    import re
    # split on sentence boundaries (naive but fine for labs)
    parts = re.split(r'(?<=[.!?])\s+', text.strip())
    parts = [p.strip(" -") for p in parts if p.strip()]
    return "\n".join(f"- {p}" for p in parts)

def transcript_audio(audio_file: str) -> str:
    if not audio_file:
        return ""

    # 1) Transcribe
    transcript = _asr(audio_file).get("text", "").strip()
    if not transcript:
        return "(No speech recognized.)"

    # 2) Summarize into key points
    # If the audio is long, you could chunk transcript first; for now keep it simple.
    summ = _summarizer(
        f"Extract the main discussion points, decisions, action items, owners, and dates from this meeting transcript:\n\n{transcript}",
        max_length=220,
        min_length=60,
        do_sample=False,
    )[0]["summary_text"]

    # 3) Bulletize
    return _bulletize(summ)

# ----------------------------- UI -----------------------------
audio_input = gr.Audio(sources="upload", type="filepath", label="Upload audio")
output_text = gr.Textbox(lines=14, label="Key points")

iface = gr.Interface(
    fn=transcript_audio,
    inputs=audio_input,
    outputs=output_text,
    title="Meeting Assistant",
    description="Upload an audio file. Whisper transcribes it; BART extracts key points."
)

iface.launch(server_name="0.0.0.0", server_port=7860)
