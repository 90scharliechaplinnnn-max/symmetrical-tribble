import re

import comfy.utils
import comfy.sd
import folder_paths


class SmartLoraLoader:
    """
    Smart LoRA Loader (Trigger-Based)

    Scans an incoming prompt string for user-defined trigger word groups
    (with slash-separated aliases, case-insensitive, whole-word matching)
    and adjusts up to 4 named LoRA slot strengths accordingly.

    - Exactly one group matched  -> use that group's strengths
    - Zero groups matched        -> use the default strengths
    - Two or more groups matched -> ambiguous, fall back to default strengths
    - The prompt text is passed through completely unmodified.
    - Only LoRA strengths are affected. No CFG / sampler settings are touched.
    """

    SLOT_NAMES = ["age", "weight", "hair", "face"]

    DEFAULT_CONFIG = (
        "# One line per trigger group.\n"
        "# Format: alias1/alias2/alias3 | age=VAL, weight=VAL, hair=VAL, face=VAL\n"
        "# Matching is case-insensitive and whole-word (so 'man' won't match inside 'woman').\n"
        "# Any slot you omit from a line falls back to that slot's default strength.\n"
        "#\n"
        "khalissa/woman/mother | age=3, weight=4, hair=0.7, face=1.2\n"
        "old man/grandpa/elderly man | age=6, weight=2, hair=0.3, face=0.9\n"
    )

    @classmethod
    def INPUT_TYPES(cls):
        lora_list = ["None"] + folder_paths.get_filename_list("loras")

        required = {
            "model": ("MODEL",),
            "clip": ("CLIP",),
            "text": ("STRING", {"forceInput": True}),
            "config": ("STRING", {
                "multiline": True,
                "default": cls.DEFAULT_CONFIG,
            }),
        }

        for slot in cls.SLOT_NAMES:
            required[f"lora_{slot}"] = (lora_list, {"default": "None"})
            required[f"default_{slot}_strength"] = (
                "FLOAT", {"default": 1.0, "min": -10.0, "max": 10.0, "step": 0.01}
            )

        return {"required": required}

    RETURN_TYPES = ("MODEL", "CLIP", "STRING", "STRING")
    RETURN_NAMES = ("MODEL", "CLIP", "text", "debug_info")
    FUNCTION = "apply"
    CATEGORY = "loaders/smart"

    # ------------------------------------------------------------------ #
    # Config parsing
    # ------------------------------------------------------------------ #
    def parse_config(self, config_text):
        groups = []
        for raw_line in config_text.splitlines():
            line = raw_line.strip()
            if not line or line.startswith("#"):
                continue
            if "|" not in line:
                continue

            keywords_part, values_part = line.split("|", 1)
            aliases = [a.strip().lower() for a in keywords_part.split("/") if a.strip()]
            if not aliases:
                continue

            strengths = {}
            for pair in values_part.split(","):
                if "=" not in pair:
                    continue
                key, val = pair.split("=", 1)
                key = key.strip().lower()
                val = val.strip()
                if key not in self.SLOT_NAMES:
                    continue
                try:
                    strengths[key] = float(val)
                except ValueError:
                    continue

            groups.append({"aliases": aliases, "strengths": strengths, "raw": line})

        return groups

    # ------------------------------------------------------------------ #
    # Trigger detection
    # ------------------------------------------------------------------ #
    def detect_groups(self, text, groups):
        lowered = text.lower()
        matched = []
        for group in groups:
            for alias in group["aliases"]:
                # word-boundary match; alias may itself contain spaces
                # (e.g. "old man"), so \b on both ends still works correctly.
                pattern = r"\b" + re.escape(alias) + r"\b"
                if re.search(pattern, lowered):
                    matched.append(group)
                    break
        return matched

    # ------------------------------------------------------------------ #
    # Main
    # ------------------------------------------------------------------ #
    def apply(self, model, clip, text, config, **kwargs):
        groups = self.parse_config(config)
        matched = self.detect_groups(text, groups)

        debug_lines = []

        if len(matched) == 1:
            resolved_strengths = matched[0]["strengths"]
            debug_lines.append(f"Matched trigger group: {' / '.join(matched[0]['aliases'])}")
        elif len(matched) == 0:
            resolved_strengths = {}
            debug_lines.append("No trigger words matched -> using defaults for all slots.")
        else:
            resolved_strengths = {}
            names = [" / ".join(g["aliases"]) for g in matched]
            debug_lines.append(
                f"{len(matched)} trigger groups matched simultaneously "
                f"({'; '.join(names)}) -> ambiguous, using defaults for all slots."
            )

        out_model, out_clip = model, clip

        for slot in self.SLOT_NAMES:
            lora_name = kwargs.get(f"lora_{slot}")
            default_strength = kwargs.get(f"default_{slot}_strength", 1.0)
            strength = resolved_strengths.get(slot, default_strength)

            if lora_name and lora_name != "None" and strength != 0:
                lora_path = folder_paths.get_full_path("loras", lora_name)
                lora_sd = comfy.utils.load_torch_file(lora_path, safe_load=True)
                out_model, out_clip = comfy.sd.load_lora_for_models(
                    out_model, out_clip, lora_sd, strength, strength
                )
                debug_lines.append(f"[{slot}] lora='{lora_name}' strength={strength}")
            else:
                debug_lines.append(f"[{slot}] lora='{lora_name}' strength={strength} (skipped)")

        return (out_model, out_clip, text, "\n".join(debug_lines))


NODE_CLASS_MAPPINGS = {
    "SmartLoraLoader": SmartLoraLoader,
}

NODE_DISPLAY_NAME_MAPPINGS = {
    "SmartLoraLoader": "Smart LoRA Loader (Trigger-Based)",
}
