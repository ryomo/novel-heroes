import os
import subprocess

from huggingface_hub import snapshot_download
from vllm import LLM, SamplingParams

import modal

image = (
    # https//hub.docker.com/layers/nvidia/cuda/12.8.1-devel-ubuntu24.04/images/sha256-4b9ed5fa8361736996499f64ecebf25d4ec37ff56e4d11323ccde10aa36e0c43
    modal.Image.from_registry(
        "nvidia/cuda:12.8.1-devel-ubuntu24.04", add_python="3.12"
    ).pip_install(
        [
            "accelerate>=1.7.0",
            "bitsandbytes>=0.46.0",
            "sentencepiece>=0.2.0",
            "torch==2.7.0",  # torch2.7.1 is not compatible with vllm
            "transformers>=4.52.4",
            "vllm>=0.9.0.1",
        ]
    )
)

APP_NAME = "llm-server"

# Model identifier for the Hugging Face model and GPU memory usage in comments
MODEL_IDENTIFIER = "google/gemma-3-4b-it"  # 10GB
# MODEL_IDENTIFIER = "google/gemma-3-12b-it"
# MODEL_IDENTIFIER = "google/gemma-3-27b-it"

# https://modal.com/docs/guide/gpu#specifying-gpu-type
GPU_NAME = "L4"
GPU_NUM = 1  # Number of GPUs to use
GPU = f"{GPU_NAME}:{GPU_NUM}"

# https://modal.com/pricing
# | GPU       | Memory | Price    |
# |-----------|--------|----------|
# | B200      | 180 GB | $6.25 /h |
# | H200      | 141 GB | $4.54 /h |
# | H100      |  80 GB | $3.95 /h |
# | A100-80GB |  80 GB | $2.50 /h |
# | A100-40GB |  40 GB | $2.10 /h |
# | L40S      |  48 GB | $1.95 /h |
# | A10G      |  24 GB | $1.10 /h |
# | L4        |  24 GB | $0.80 /h |
# | T4        |  16 GB | $0.59 /h |

VOLUME_NAME = APP_NAME + "-volume"
MOUNT_VOLUME = modal.Volume.from_name(VOLUME_NAME, create_if_missing=True)

MOUNT_DIR = "/data"
MODEL_SNAPSHOT = MOUNT_DIR + "/" + MODEL_IDENTIFIER.split("/")[-1] + "/snapshot"
MODEL_CACHE = MOUNT_DIR + "/" + MODEL_IDENTIFIER.split("/")[-1] + "/cache"

app = modal.App(APP_NAME, image=image)

# NOTE: `@app.cls`, `@modal.enter()`, and `@modal.method()` are used like `@app.function()`
# https://modal.com/docs/guide/lifecycle-functions


@app.cls(
    gpu=GPU,
    image=image,
    volumes={MOUNT_DIR: MOUNT_VOLUME},
    secrets=[modal.Secret.from_name("huggingface-secret")],
    scaledown_window=15 * 60,
    timeout=30 * 60,
)
class VLLMModel:

    @modal.enter()
    def setup(self):
        self._download_model(repo_id=MODEL_IDENTIFIER)
        self._load_model()

    def _download_model(self, repo_id: str):

        print(f"🦙 downloading model from {repo_id} if not present")

        huggingface_token = os.environ.get("HUGGINGFACE_TOKEN")

        snapshot_download(
            repo_id=repo_id,
            local_dir=MODEL_SNAPSHOT,
            token=huggingface_token,
        )

        MOUNT_VOLUME.commit()  # ensure other Modal Functions can see our writes before we quit

    def _load_model(self):
        # vLLM requires "HF_TOKEN" environment variable to access Hugging Face models
        huggingface_token = os.environ.get("HUGGINGFACE_TOKEN")
        if huggingface_token:
            os.environ["HF_TOKEN"] = huggingface_token

        self.llm = LLM(
            model=MODEL_IDENTIFIER,
            tensor_parallel_size=1,
            dtype="bfloat16",
            max_model_len=2048,  # Input 1024 + Output 512 + Margin
            gpu_memory_utilization=0.9,
            trust_remote_code=True,
            download_dir=MODEL_CACHE,
        )

        # Show GPU information
        subprocess.run(["nvidia-smi"])

    @modal.method()
    def generate(self, chat_history):
        """Generate a response using vLLM"""

        tokenizer = self.llm.get_tokenizer()

        formatted_text = tokenizer.apply_chat_template(
            chat_history,
            tokenize=False,
            add_generation_prompt=True,
        )

        sampling_params = SamplingParams(
            temperature=1.0,
            top_k=50,
            top_p=1.0,
            max_tokens=512,
        )

        outputs = self.llm.generate([formatted_text], sampling_params)
        response = outputs[0].outputs[0].text

        return response

    @modal.method()
    def generate_stream(self, chat_history):
        """Generate a streaming response using vLLM"""

        tokenizer = self.llm.get_tokenizer()
        formatted_text = tokenizer.apply_chat_template(
            chat_history,
            tokenize=False,
            add_generation_prompt=True,
        )

        sampling_params = SamplingParams(
            temperature=1.0,
            top_k=50,
            top_p=1.0,
            max_tokens=512,
        )

        # Streaming generation with vLLM
        for output in self.llm.generate([formatted_text], sampling_params):
            for completion_output in output.outputs:
                yield completion_output.text


@app.local_entrypoint()
def main():
    SYSTEM_PROMPT = "You are a friendly Chatbot. Please respond in the same language as the user."

    # Initialize chat history list
    chat_history = []
    chat_history.append(
        {"role": "system", "content": [{"type": "text", "text": SYSTEM_PROMPT}]},
    )

    user_prompt = "Hi!"
    print(f"USER: {user_prompt}\n")
    chat_history.append(
        {
            "role": "user",
            "content": [
                # {"type": "image", "url": "https://huggingface.co/datasets/huggingface/documentation-images/resolve/main/p-blog/candy.JPG"},
                {"type": "text", "text": user_prompt}
            ],
        }
    )

    model = VLLMModel()
    response = model.generate.remote(chat_history)

    print("AI:", response)
    chat_history.append(
        {"role": "assistant", "content": [{"type": "text", "text": response}]}
    )
