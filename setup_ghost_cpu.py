import os
import shutil
import subprocess
import sys
import urllib.request
import zipfile
from pathlib import Path

REPO_ZIP = "https://codeload.github.com/start-life/ghost-2.0/zip/refs/heads/main"
APP_HOME = Path.home() / ".ace_swapping_pro"
GHOST_DIR = APP_HOME / "ghost-2.0"
VENV = GHOST_DIR / ".venv"
PYTHON = VENV / "Scripts" / "python.exe"
PROJECT_DIR = Path(__file__).resolve().parent

def run(args, cwd=None):
    print("\n>", " ".join(map(str, args)), flush=True)
    subprocess.check_call(list(map(str, args)), cwd=str(cwd) if cwd else None)

def main():
    if sys.version_info[:2] != (3, 10):
        raise SystemExit("Instale Python 3.10 de 64 bits e execute novamente.")
    APP_HOME.mkdir(parents=True, exist_ok=True)
    if not (GHOST_DIR / "inference.py").is_file():
        archive = APP_HOME / "ghost-2.0.zip"
        temp = APP_HOME / "ghost-extract"
        print("Baixando o código do GHOST 2.0...", flush=True)
        urllib.request.urlretrieve(REPO_ZIP, archive)
        shutil.rmtree(temp, ignore_errors=True)
        temp.mkdir(parents=True, exist_ok=True)
        with zipfile.ZipFile(archive) as z:
            z.extractall(temp)
        roots = list(temp.glob("ghost-2.0-*"))
        if not roots:
            raise RuntimeError("O pacote GHOST baixado está vazio ou em formato inesperado.")
        shutil.rmtree(GHOST_DIR, ignore_errors=True)
        shutil.move(str(roots[0]), str(GHOST_DIR))
        archive.unlink(missing_ok=True)
        shutil.rmtree(temp, ignore_errors=True)

    # The upstream helper defaults normalize_and_torch(..., use_cuda=True).
    # This app deliberately runs GHOST on CPU, so patch its two inference calls.
    inference_utils = GHOST_DIR / "src" / "utils" / "inference.py"
    if not inference_utils.is_file():
        raise RuntimeError("Arquivo src/utils/inference.py não encontrado no GHOST baixado.")
    inference_text = inference_utils.read_text(encoding="utf-8")
    inference_text = inference_text.replace(
        "arc = normalize_and_torch(arc)",
        "arc = normalize_and_torch(arc, use_cuda=False)"
    )
    inference_text = inference_text.replace(
        "wide = normalize_and_torch(wide)",
        "wide = normalize_and_torch(wide, use_cuda=False)"
    )
    if "normalize_and_torch(arc, use_cuda=False)" not in inference_text or "normalize_and_torch(wide, use_cuda=False)" not in inference_text:
        raise RuntimeError("Não foi possível aplicar a correção de execução CPU no GHOST.")
    inference_utils.write_text(inference_text, encoding="utf-8")
    # The reusable Gradio pipeline calls normalize_and_torch without an explicit
    # device flag. Default it to CPU so image and video inference never call .cuda().
    inference_text = inference_utils.read_text(encoding="utf-8")
    inference_text = inference_text.replace("def normalize_and_torch(image: np.ndarray, use_cuda = True)", "def normalize_and_torch(image: np.ndarray, use_cuda = False)")
    inference_utils.write_text(inference_text, encoding="utf-8")

    video_source = PROJECT_DIR / "ghost_video.py"
    if not video_source.is_file():
        raise RuntimeError("ghost_video.py não foi encontrado no pacote.")
    shutil.copy2(video_source, GHOST_DIR / "ace_video_inference.py")

    if not PYTHON.is_file():
        run([sys.executable, "-m", "venv", VENV])

    run([PYTHON, "-m", "pip", "install", "--upgrade", "pip", "setuptools", "wheel"])
    run([PYTHON, "-m", "pip", "install", "torch==2.6.0", "torchvision==0.21.0", "--index-url", "https://download.pytorch.org/whl/cpu"])
    run([PYTHON, "-m", "pip", "install", "-r", PROJECT_DIR / "requirements-ghost-cpu.txt"])
    print("\nBaixando os pesos e modelos necessários. Isso pode ocupar vários GB e demorar.", flush=True)
    run([PYTHON, GHOST_DIR / "download_weights.py"], cwd=GHOST_DIR)
    print("\nInstalação concluída. Abra o ACE SWAPPING PRO e selecione 'Cabeça + cabelo'.", flush=True)

if __name__ == "__main__":
    main()
