"""Modèles du service vocal : versions figées et téléchargement manuel.

    docker compose exec speech python modeles.py

Rien n'est téléchargé au démarrage. Une fois les fichiers présents, le service n'utilise plus Internet.
"""

import os
from pathlib import Path

MODELS = Path("/models")

WHISPER = {
    # Nom : dépôt, version, taille en Mo. Temps comparés dans docs/voix.md.
    "base": ("Systran/faster-whisper-base", "ebe41f70d5b6dfa9166e2c581c45c9c0cfc57b66", 145),
    "small": ("Systran/faster-whisper-small", "536b0662742c02347bc0e980a01041f333bce120", 490),
}
WHISPER_MODEL = os.environ.get("WHISPER_MODEL") or "small"
if WHISPER_MODEL not in WHISPER:
    raise ValueError(f"WHISPER_MODEL doit valoir {' ou '.join(WHISPER)}.")
VOICES = ("rhasspy/piper-voices", "8d2c956a41f53fda9e69322732b123196795ab29")

WHISPER_DIR = MODELS / f"whisper-{WHISPER_MODEL}"
VOICES_DIR = MODELS / "voix"

# Il n'existe pas de voix Piper en darija : la voix arabe est utilisée.
VOICE_FILES = {
    "fr": "fr/fr_FR/siwis/medium/fr_FR-siwis-medium.onnx",
    "ar": "ar/ar_JO/kareem/medium/ar_JO-kareem-medium.onnx",
    "ary": "ar/ar_JO/kareem/medium/ar_JO-kareem-medium.onnx",
}


def download() -> None:
    from huggingface_hub import hf_hub_download, snapshot_download

    repo, revision, size = WHISPER[WHISPER_MODEL]
    print(f"Téléchargement de Whisper {WHISPER_MODEL} (environ {size} Mo)...", flush=True)
    snapshot_download(repo, revision=revision, local_dir=WHISPER_DIR)
    repo, revision = VOICES
    for name in sorted(set(VOICE_FILES.values())):
        print(f"Téléchargement de la voix {Path(name).stem} (environ 60 Mo)...", flush=True)
        for file in (name, f"{name}.json"):
            hf_hub_download(repo, file, revision=revision, local_dir=VOICES_DIR)
    print("Modèles prêts.")


if __name__ == "__main__":
    download()
