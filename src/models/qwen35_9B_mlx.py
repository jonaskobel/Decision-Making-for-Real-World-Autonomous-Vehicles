from huggingface_hub.utils import disable_progress_bars

disable_progress_bars()
from pathlib import Path
import mlx.core as mx
from mlx_vlm import load, stream_generate
from mlx_vlm.prompt_utils import apply_chat_template


class VLM(): 

    def __init__(self): 
        model