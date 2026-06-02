import torch
from transformers import pipeline
import gradio as gr

# Load the ASR pipeline once at startup (much faster than reloading per request)
asr = pipeline(
    task="automatic-speech-recognition",
    model="openai/whisper-base",            # try "openai/whisper-small" if you have a GPU
    device=0 if torch.cuda.is_available() else -1
)

# Function to transcribe audio using the Whisper model
def transcript_audio(audio_file: str) -> str:
    if not audio_file:
        return ""
    # Run inference and return just the text
    result = asr(audio_file)
    return result.get("text", "")

# Set up Gradio interface
audio_input = gr.Audio(sources="upload", type="filepath", label="Upload audio")
output_text = gr.Textbox(lines=6, label="Transcript")

# Create the Gradio interface with the function, inputs, and outputs
iface = gr.Interface(
    fn=transcript_audio,
    inputs=audio_input,
    outputs=output_text,
    title="Audio Transcription App",
    description="Upload an audio file and get a Whisper transcription."
)

# Launch the Gradio app
iface.launch(server_name="0.0.0.0", server_port=7860)
