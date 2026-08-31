# Smart LoRA Loader (Trigger-Based)

A custom ComfyUI node that scans a prompt string for **your own** trigger
words/phrases and automatically sets the strengths of up to 4 named LoRA
slots (`age`, `weight`, `hair`, `face`) accordingly.

## Install

1. Copy this whole `smart_lora_loader` folder into `ComfyUI/custom_nodes/`.
2. Restart ComfyUI.
3. Find the node under **loaders/smart -> Smart LoRA Loader (Trigger-Based)**.

## Where it goes in your workflow

Replace your existing LoraLoader chain with this node, in the same spot:

```
CheckpointLoader ──► SmartLoraLoader ──► CLIPTextEncode (positive) ──► KSampler
   model, clip         │   │      │
                        │   │      └─ text (passthrough, unmodified)
                        │   └─ CLIP (with resolved LoRAs applied)
                        └─ MODEL (with resolved LoRAs applied)
```

- `text` input: feed it the same string you're using in your positive
  CLIPTextEncode (e.g. from a text box / primitive node).
- `text` output: identical to the input — nothing is stripped or rewritten.
  Wire this into your CLIPTextEncode so the prompt and the detection always
  stay in sync.

## Config box syntax

Each line defines one trigger group:

```
alias1/alias2/alias3 | age=VAL, weight=VAL, hair=VAL, face=VAL
```

Example:

```
khalissa/woman/mother | age=3, weight=4, hair=0.7, face=1.2
old man/grandpa/elderly man | age=6, weight=2, hair=0.3, face=0.9
```

Rules:
- **Aliases are slash-separated** — any one of them matching triggers the
  whole group. So `khalissa`, `woman`, and `mother` all resolve to the same
  strengths.
- **Case-insensitive** — `Woman`, `WOMAN`, and `woman` all match.
- **Whole-word matching** — `man` will not accidentally match inside
  `woman`.
- **Multi-word aliases work** — e.g. `old man` as a single alias.
- Lines starting with `#` are comments and ignored.
- Any slot you leave out of a line (e.g. no `hair=` given) falls back to
  that slot's **default strength** widget on the node.

## Trigger resolution logic

- **Exactly one group matches** the prompt -> its strengths are used.
- **No group matches** -> every slot uses its default strength.
- **Two or more groups match at once** -> ambiguous, so every slot falls
  back to its default strength (nothing is guessed/blended).

## What it does NOT do

- Does not remove or alter the trigger word in the prompt text.
- Does not touch CFG scale, sampler, steps, or any generation setting.
- Only affects the strength values passed into `comfy.sd.load_lora_for_models`
  for the 4 configured LoRA slots.

## The `debug_info` output

The node also outputs a `debug_info` string showing which group (if any)
matched and the final strength applied to each slot — useful to wire into
a "Show Text" node while you're tuning your config.

## Extending beyond 4 slots

Right now the slots are hardcoded to `age / weight / hair / face` to match
the example you described. If you want more slots (e.g. `outfit`,
`lighting`), the `SLOT_NAMES` list at the top of `nodes.py` is the only
place that needs editing — the rest of the logic (parsing, matching,
fallback-to-default) is generic and will pick up new slots automatically.
