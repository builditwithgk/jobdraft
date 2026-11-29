"""An OpenAI-compatible vision model server on Modal, used by `jobdraft modal setup`.

Modal runs this file; jobdraft never imports it. The server scales to zero when
idle and never runs more than one container, which limits spend.

Authentication is the model server's own API key, kept in a Modal secret. jobdraft
sends the same key with each request.
"""

import json
import os
import subprocess

import modal

MODEL_NAME = "Qwen/Qwen3-VL-30B-A3B-Instruct-FP8"
SERVED_NAME = "jobdraft-model"  # matches the Modal preset's model name
GPU = "L40S"  # 48 GB; use "A100-80GB" if the server runs out of memory at start
SCALEDOWN_SECONDS = 3 * 60
MAX_MODEL_LEN = 16384
PORT = 8000

image = (
    modal.Image.from_registry("nvidia/cuda:12.9.0-devel-ubuntu22.04", add_python="3.12")
    .entrypoint([])
    .uv_pip_install("vllm==0.21.0")
    .env({"HF_XET_HIGH_PERFORMANCE": "1"})
)
weights = modal.Volume.from_name("huggingface-cache", create_if_missing=True)
compiled = modal.Volume.from_name("vllm-cache", create_if_missing=True)
volumes = {"/root/.cache/huggingface": weights, "/root/.cache/vllm": compiled}

app = modal.App("jobdraft-llm")


@app.function(image=image, volumes=volumes, timeout=30 * 60)
def download_weights():
    from huggingface_hub import snapshot_download

    snapshot_download(MODEL_NAME)
    weights.commit()
    print(f"cached {MODEL_NAME}")


@app.server(
    image=image,
    gpu=GPU,
    volumes=volumes,
    secrets=[modal.Secret.from_name("jobdraft-llm-key")],
    port=PORT,
    scaledown_window=SCALEDOWN_SECONDS,
    startup_timeout=15 * 60,
    max_containers=1,
    target_concurrency=16,
    unauthenticated=True,  # no Modal proxy sign-in; the server's --api-key guards it
)
class Server:
    @modal.enter()
    def start(self):
        self.process = subprocess.Popen(
            [
                "vllm", "serve", MODEL_NAME,
                "--served-model-name", SERVED_NAME,
                "--api-key", os.environ["VLLM_API_KEY"],
                "--host", "0.0.0.0",
                "--port", str(PORT),
                "--max-model-len", str(MAX_MODEL_LEN),
                "--gpu-memory-utilization", "0.90",
                "--limit-mm-per-prompt", json.dumps({"image": 1, "video": 0}),
            ]
        )

    @modal.exit()
    def stop(self):
        self.process.terminate()
