"""Ortam kontrolü: GPU, kütüphaneler, ffmpeg ve .env anahtarları."""
import os
import shutil

from dotenv import load_dotenv

load_dotenv()

import torch

print("torch", torch.__version__, "| CUDA:", torch.cuda.is_available())
if torch.cuda.is_available():
    print("GPU:", torch.cuda.get_device_name(0))
    x = torch.randn(1024, 1024, device="cuda")
    print("GPU matmul OK:", float((x @ x).sum()) == float((x @ x).sum()))

import onnxruntime as ort

print("onnxruntime providers:", ort.get_available_providers())

for mod in ("whisperx", "pyannote.audio", "insightface", "scenedetect", "yt_dlp", "openai", "edge_tts", "piper", "tvacc.llm", "tvacc.tts"):
    __import__(mod)
    print("import OK:", mod)

print("ffmpeg:", shutil.which("ffmpeg") or "BULUNAMADI")
for key in ("HF_TOKEN", "OPENAI_API_KEY", "DASHSCOPE_API_KEY", "ZHIPUAI_API_KEY", "DEEPSEEK_API_KEY"):
    print(f"{key}:", "dolu" if os.getenv(key) else "boş")
