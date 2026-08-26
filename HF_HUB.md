DOWNLOUD MODEL & MANAGE HF CACHE: 

In bash: 
python3 -m pip install -U huggingface_hub hf-xet

HF_HUB_DOWNLOAD_TIMEOUT=300 \
HF_HUB_ETAG_TIMEOUT=60 \
HF_XET_NUM_CONCURRENT_RANGE_GETS=4 \
hf download mlx-community/Qwen3.5-9B-MLX-4bit --max-workers 1


MODEL AND HF CACHE: (cach liegt unter: ~/.cache/huggingface/hub)

- Modelle anzeigen: hf cache ls --sort size:desc
- Nur die Modellnamen: hf cache ls --quiet | awk '/^model\//'
- Alle vorhandenen Modellversionen/Snapshots:: hf cache ls --revisions --sort size:desc

- Modelle löschen:  hf cache rm model/mlx-community/Qwen3.5-9B-MLX-4bit --dry-run
                    hf cache rm model/mlx-community/Qwen3.5-9B-MLX-4bit

- Downloads & Reste löschen:    hf cache prune --dry-run
                                hf cache prune

- Xet-Cache prüfen:     du -sh "$HOME/.cache/huggingface/xet" 2>/dev/null
                        rm -rf "$HOME/.cache/huggingface/xet"


HF_HUB_DOWNLOAD_TIMEOUT=300 \
HF_HUB_ETAG_TIMEOUT=60 \
HF_XET_NUM_CONCURRENT_RANGE_GETS=4 \
hf download mlx-community/gemma-4-12B-it-4bit --max-workers 1