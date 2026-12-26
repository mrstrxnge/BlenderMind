# Local vision models

## Choosing a model

For an M4 Pro with 24 GB unified memory, start with **Qwen3.5 4B Q4_K_M** for frequent Live decisions. Try **Qwen3.5 9B Q4_K_M** when dialogue and image interpretation matter more than response time. The 9B model is a candidate for local testing. No comparative benchmark on this Mac is available.

The [9B GGUF files](https://huggingface.co/unsloth/Qwen3.5-9B-GGUF/tree/main) include Qwen3.5-9B-Q4_K_M.gguf (5.68 GB) and mmproj-F16.gguf (918 MB). These are file sizes. The model server, context cache, Blender scene, rendering and macOS also use memory. Use a matching projector from the same model release.

## Live

Place one pair per distinct prefix in `~/Library/Application Support/BlenderMind/models/`. For example, rename the two downloaded files to the following names.

- `qwen35-9b-q4.gguf`
- `qwen35-9b-mmproj.gguf`

The [app](../app/BlenderMind/Sources/Engine.swift) chooses one matching weight file per projector. Give different quantizations distinct prefixes. Relaunch the app to scan the folder. The selector appears when multiple models are available. Switching restarts llama-server while Blender continues. Live requests an 8,192-token server context with two slots and disables reasoning. The packaging script has no 9B build preset.

## Foundation

Point the launcher at the files directly. The following example reuses the renamed Live pair.

```bash
models="$HOME/Library/Application Support/BlenderMind/models"
BM_FOUNDATION_MODEL="$models/qwen35-9b-q4.gguf" \
BM_FOUNDATION_MMPROJ="$models/qwen35-9b-mmproj.gguf" \
bash tools/run_foundation_mac.sh --fixture --llama
```

Set `BM_FOUNDATION_LLAMA` if llama-server is outside the default Homebrew path. The launcher requests an 8,192-token context. To use an existing server, omit `--llama` and set `BM_FOUNDATION_SERVER` to its loopback URL.

## Short comparison

Use the same paused scene, camera and questions for both models. In Foundation, start from equivalent copies of the same saved profile and repeat the [self-questions](FOUNDATION.md#passive-self-model). The Live selector and the Foundation launcher are separate. Ask what is visible, move one visible object, then ask what changed. Include a repeated question and one unrelated follow-up. Record first and subsequent response times separately, visible errors, unsupported claims and macOS memory pressure. Check structured action validity separately in Live. Keep the 4B model if 9B causes sustained swapping or makes interaction too slow.
