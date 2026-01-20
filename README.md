
markdown
 🎧 Audio Remixer Pipeline

A command-line tool for automated audio remixing using Python, Spleeter, PyDub, and FFmpeg. This project separates vocals and instruments, applies mood-based audio effects, and exports remixed tracks with reproducible presets.

 📌 Features

- Stem separation using [Spleeter](https://github.com/deezer/spleeter)
- Audio effects: speed change, EQ, reverb, ducking
- Mood-based presets: `happy`, `sad`, `chill`, `energetic`, `cinematic`
- Batch processing and reproducible outputs via `--seed`
- CLI interface with argparse
- Supports MP3, WAV, FLAC formats

 🛠 Installation

 1. Install Miniconda (recommended on Windows)

Download and install [Miniconda](https://docs.conda.io/en/latest/miniconda.html)  
Default path: `C:\Users\nanda\miniconda3`

 2. Add to PATH

Add the following folders to your system PATH:

C:\Users\nanda\miniconda3
C:\Users\nanda\miniconda3\Scripts
C:\Users\nanda\miniconda3\Library\bin


 3. Install FFmpeg

Download FFmpeg from [ffmpeg.org](https://ffmpeg.org/download.html)  
Extract and add `C:\ffmpeg\bin` to your PATH  
Verify with:
bash
ffmpeg -version


 4. Install Python packages

Using Conda:
bash
conda create -n remix python=3.10
conda activate remix
conda install -c conda-forge spleeter pydub


Or using pip:
bash
pip install spleeter pydub


 🚀 Usage

bash
python remix_pipeline.py --input song.mp3 --preset happy --variations 3 --format mp3 --outdir remixes --seed 42


 Options

| Flag           | Description                              |
|----------------|------------------------------------------|
| `--input`      | Path to input audio file                 |
| `--preset`     | Remix preset (`happy`, `sad`, etc.)      |
| `--variations` | Number of randomized outputs per preset  |
| `--format`     | Output format (`mp3`, `wav`, `flac`)     |
| `--outdir`     | Output folder                            |
| `--seed`       | Random seed for reproducibility          |
| `--save-stems` | Keep separated stems                     |

 🎨 Presets

| Preset     | Description                                      |
|------------|--------------------------------------------------|
| `happy`    | Bright tempo, light reverb, upbeat EQ            |
| `sad`      | Slower tempo, mellow EQ, deeper reverb           |
| `chill`    | Soft reverb, low-pass EQ, relaxed feel           |
| `energetic`| Fast tempo, punchy EQ, minimal ducking           |
| `cinematic`| Wide stereo, deep reverb, balanced EQ            |

 🧩 Troubleshooting

- `'conda' not recognized` → Add Miniconda to PATH
- `'pip' not recognized` → Use `python -m pip install ...`
- `'ffmpeg' not found` → Install FFmpeg and add to PATH
- `PyDub errors` → FFmpeg missing or wrong format

 📈 Performance Tips

- Use `--seed` for consistent output
- Use `--workers` to enable parallel export
- Avoid reprocessing already remixed files

 🔮 Future Scope

- GUI or web interface (Streamlit/Flask)
- Custom user-defined presets
- Convolution reverb with impulse responses
- Real-time preview and DAW integration

 📂 License

MIT License. See `LICENSE` file for details.

📎 References

- [Spleeter](https://github.com/deezer/spleeter)
- [PyDub](https://pydub.com/)
- [FFmpeg](https://ffmpeg.org/)
- argparse [(docs.python.org in Bing)](https://www.bing.com/search?q="https%3A%2F%2Fdocs.python.org%2F3%2Flibrary%2Fargparse.html")

