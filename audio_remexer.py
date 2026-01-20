#!/usr/bin/env python3
"""
remix_pipeline.py
Expanded remix pipeline: CLI, presets, randomized variations, ducking, parallel export.
Requires: pydub, spleeter installed and on PATH, ffmpeg available to pydub.
"""

import argparse
import subprocess
import os
import sys
import logging
import random
import tempfile
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor, as_completed
from pydub import AudioSegment, effects

# ---------- Utilities ----------

def run_cmd(cmd):
    logging.debug("Running command: %s", " ".join(cmd))
    subprocess.run(cmd, check=True)

def ensure_dir(path):
    Path(path).mkdir(parents=True, exist_ok=True)

# ---------- Spleeter separation ----------

def separate_stems(input_path, out_dir="separated", model="4stems"):
    """
    Run spleeter to separate stems. model examples: '2stems', '4stems', '5stems'.
    Output folder structure: out_dir/<track>/
    """
    ensure_dir(out_dir)
    cmd = ["spleeter", "separate", "-p", model, "-o", out_dir, input_path]
    run_cmd(cmd)
    # Spleeter will create out_dir/<basename>/

# ---------- Audio helpers ----------

def load_stems(folder):
    """
    Load available stems from a Spleeter output folder.
    Supports common filenames for 2- and 4-stem models.
    Returns dict with keys like 'vocals','drums','bass','other','accompaniment'
    """
    mapping = {}
    folder = Path(folder)
    candidates = {
        "vocals": ["vocals.wav", "vocals.mp3"],
        "drums": ["drums.wav", "drums.mp3"],
        "bass": ["bass.wav", "bass.mp3"],
        "other": ["other.wav", "other.mp3"],
        "accompaniment": ["accompaniment.wav", "accompaniment.mp3", "accompaniment.flac"]
    }
    for key, names in candidates.items():
        for n in names:
            p = folder / n
            if p.exists():
                mapping[key] = AudioSegment.from_file(p)
                break
    # If only accompaniment exists and no drums/bass/other, try to split accompaniment into 'other'
    if "accompaniment" in mapping and "drums" not in mapping:
        mapping.setdefault("other", mapping["accompaniment"])
    # Ensure vocals exist
    if "vocals" not in mapping:
        raise FileNotFoundError(f"No vocals stem found in {folder}")
    # Provide defaults for missing stems as silent segments of same length
    length_ms = len(mapping["vocals"])
    for k in ("drums","bass","other"):
        if k not in mapping:
            mapping[k] = AudioSegment.silent(duration=length_ms)
    return mapping

def speed_change(sound, speed=1.0):
    if speed == 1.0:
        return sound
    new_frame_rate = int(sound.frame_rate * speed)
    return sound._spawn(sound.raw_data, overrides={"frame_rate": new_frame_rate}).set_frame_rate(sound.frame_rate)

def reverb_like(sound, decay=0.6, delay_ms=120):
    # Simple echo-based reverb approximation
    echo = sound - 8
    echo = echo.delay(delay_ms)
    atten = int(10 * (1 - decay))
    return sound.overlay(echo - atten)

def duck_accompaniment(vocals, accompaniment, threshold_db=-20, reduction_db=8, attack_ms=20, release_ms=200):
    """
    Simple ducking: when vocals exceed threshold, reduce accompaniment by reduction_db.
    Implemented by slicing accompaniment into small frames and applying gain.
    """
    frame_ms = 50
    out = AudioSegment.empty()
    for i in range(0, len(vocals), frame_ms):
        v_seg = vocals[i:i+frame_ms]
        a_seg = accompaniment[i:i+frame_ms]
        if v_seg.dBFS > threshold_db:
            out += a_seg - reduction_db
        else:
            out += a_seg
    return out

def apply_eq(sound, low_pass=None, high_pass=None):
    s = sound
    if low_pass:
        s = s.low_pass_filter(low_pass)
    if high_pass:
        s = s.high_pass_filter(high_pass)
    return s

# ---------- Preset system ----------

DEFAULT_PRESETS = {
    "happy": {
        "drums_speed": 1.08, "bass_speed": 1.05, "vocals_gain_db": 0,
        "reverb_decay": 0.45, "low_pass_other": None, "duck": True
    },
    "sad": {
        "vocals_speed": 0.92, "vocals_gain_db": -3, "bass_speed": 0.9,
        "low_pass_other": 4000, "reverb_decay": 0.25, "duck": False
    },
    "chill": {
        "vocals_gain_db": -2, "low_pass_vocals": 6000, "reverb_decay": 0.7, "duck": False
    },
    "energetic": {
        "drums_speed": 1.15, "vocals_gain_db": 1, "bass_gain_db": 0, "duck": True
    },
    "cinematic": {
        "vocals_gain_db": -1, "reverb_decay": 0.8, "low_pass_other": 5000, "duck": False
    }
}

def apply_preset_map(stems, preset_name, rng=random, variation_scale=0.05):
    """
    Apply a preset using a parameter map. rng is a random.Random instance for deterministic variations.
    variation_scale controls how much random jitter to apply to numeric params.
    """
    pmap = DEFAULT_PRESETS.get(preset_name)
    if pmap is None:
        raise ValueError("Unknown preset: " + preset_name)

    vocals = stems["vocals"]
    drums = stems["drums"]
    bass = stems["bass"]
    other = stems["other"]

    # Helper to jitter numeric params
    def jitter(val):
        if val is None or not isinstance(val, (int, float)):
            return val
        jittered = val * (1 + rng.uniform(-variation_scale, variation_scale))
        return jittered

    # Apply speeds and gains
    if "drums_speed" in pmap:
        drums = speed_change(drums, jitter(pmap["drums_speed"]))
    if "bass_speed" in pmap:
        bass = speed_change(bass, jitter(pmap["bass_speed"]))
    if "vocals_speed" in pmap:
        vocals = speed_change(vocals, jitter(pmap["vocals_speed"]))

    if "vocals_gain_db" in pmap:
        vocals = vocals + int(jitter(pmap["vocals_gain_db"]))
    if "bass_gain_db" in pmap:
        bass = bass + int(jitter(pmap["bass_gain_db"]))
    if "drums_gain_db" in pmap:
        drums = drums + int(jitter(pmap["drums_gain_db"]))

    # EQ
    if "low_pass_vocals" in pmap:
        vocals = vocals.low_pass_filter(int(jitter(pmap["low_pass_vocals"])))
    if "low_pass_other" in pmap:
        other = other.low_pass_filter(int(jitter(pmap["low_pass_other"])))

    # Reverb
    if "reverb_decay" in pmap:
        vocals = reverb_like(vocals, decay=jitter(pmap["reverb_decay"]))

    # Ducking
    mix_accompaniment = drums + bass + other
    if pmap.get("duck", False):
        mix_accompaniment = duck_accompaniment(vocals, mix_accompaniment, threshold_db=-22, reduction_db=8)

    # Combine: keep vocals prominent
    mix = vocals.overlay(mix_accompaniment)
    # Normalize and return
    return effects.normalize(mix)

# ---------- Export helpers ----------

def export_audio(segment, out_path, fmt="mp3", bitrate="192k"):
    ensure_dir(Path(out_path).parent)
    if fmt == "mp3":
        segment.export(out_path, format="mp3", bitrate=bitrate)
    else:
        segment.export(out_path, format=fmt)

# ---------- Main pipeline ----------

def process_variation(stems, preset, outdir, base_name, idx, fmt, rng_seed):
    rng = random.Random(rng_seed)
    out_segment = apply_preset_map(stems, preset, rng=rng)
    out_segment = effects.normalize(out_segment)
    filename = f"{base_name}_{preset}_{idx}.{fmt}"
    out_path = Path(outdir) / filename
    export_audio(out_segment, out_path, fmt=fmt)
    logging.info("Exported %s", out_path)
    return str(out_path)

def parse_args():
    parser = argparse.ArgumentParser(description="Remix pipeline with presets and variations")
    parser.add_argument("--input", "-i", required=True, help="Input audio file")
    parser.add_argument("--outdir", "-o", default="remixes", help="Output directory")
    parser.add_argument("--model", "-m", default="4stems", help="Spleeter model (2stems,4stems,5stems)")
    parser.add_argument("--preset", "-p", default="all", help="Preset name or 'all'")
    parser.add_argument("--variations", "-n", type=int, default=3, help="Variations per preset")
    parser.add_argument("--format", "-f", default="mp3", choices=["mp3","wav","flac"], help="Export format")
    parser.add_argument("--save-stems", action="store_true", help="Keep separated stems")
    parser.add_argument("--seed", type=int, default=None, help="Random seed for reproducible variations")
    parser.add_argument("--workers", type=int, default=4, help="Parallel export workers")
    parser.add_argument("--verbose", "-v", action="store_true", help="Verbose logging")
    return parser.parse_args()

def main():
    args = parse_args()
    logging.basicConfig(level=logging.DEBUG if args.verbose else logging.INFO, format="%(levelname)s: %(message)s")

    input_path = Path(args.input)
    if not input_path.exists():
        logging.error("Input file not found: %s", input_path)
        sys.exit(1)

    outdir = Path(args.outdir)
    ensure_dir(outdir)

    # Run separation
    logging.info("Separating stems using model %s...", args.model)
    try:
        separate_stems(str(input_path), out_dir=str(outdir), model=args.model)
    except subprocess.CalledProcessError as e:
        logging.error("Spleeter failed: %s", e)
        sys.exit(1)

    # Locate spleeter output folder (outdir/<basename>)
    track_folder = outdir / input_path.stem
    if not track_folder.exists():
        # fallback: maybe spleeter created a folder with full filename
        track_folder = outdir / input_path.name
    if not track_folder.exists():
        logging.error("Could not find separated stems folder in %s", outdir)
        sys.exit(1)

    logging.info("Loading stems from %s", track_folder)
    stems = load_stems(track_folder)

    # Optionally remove stems later if not requested to save
    save_stems = args.save_stems

    presets = [args.preset] if args.preset != "all" else list(DEFAULT_PRESETS.keys())
    base_name = input_path.stem

    # Prepare tasks
    tasks = []
    rng_master = random.Random(args.seed)
    seeds = [rng_master.randint(0, 2**32 - 1) for _ in range(len(presets) * args.variations)]

    logging.info("Preparing %d tasks (%d presets x %d variations)", len(seeds), len(presets), args.variations)

    # Use ThreadPoolExecutor for parallel exports
    exported = []
    with ThreadPoolExecutor(max_workers=args.workers) as ex:
        futures = []
        seed_idx = 0
        for preset in presets:
            for i in range(1, args.variations + 1):
                seed_val = seeds[seed_idx]
                seed_idx += 1
                futures.append(ex.submit(process_variation, stems, preset, outdir, base_name, i, args.format, seed_val))
        for fut in as_completed(futures):
            try:
                exported_path = fut.result()
                exported.append(exported_path)
            except Exception as e:
                logging.error("Task failed: %s", e)

    logging.info("Exported %d files", len(exported))

    if not save_stems:
        # remove separated folder to keep only remixes
        try:
            import shutil
            shutil.rmtree(track_folder)
            logging.debug("Removed temporary stems folder %s", track_folder)
        except Exception:
            logging.debug("Could not remove stems folder; leaving it in place.")

    logging.info("Done. Files are in %s", outdir)

if __name__ == "__main__":
    main()