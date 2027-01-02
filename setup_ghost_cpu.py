import os
import shutil
import subprocess
import sys
import urllib.request
import zipfile
from pathlib import Path

GHOST_COMMIT = "e3dce3e11585148d06923562a4cc0ad82767355d"
REPO_ZIP = f"https://codeload.github.com/start-life/ghost-2.0/zip/{GHOST_COMMIT}"
APP_HOME = Path.home() / ".ace_swapping_pro"
GHOST_DIR = APP_HOME / "ghost-2.0"
VENV = GHOST_DIR / ".venv"
PYTHON = VENV / "Scripts" / "python.exe"
PROJECT_DIR = Path(__file__).resolve().parent

def run(args, cwd=None):
    print("\n>", " ".join(map(str, args)), flush=True)
    subprocess.check_call(list(map(str, args)), cwd=str(cwd) if cwd else None)

def download(url, destination, attempts=3):
    temporary = destination.with_suffix(destination.suffix + ".part")
    last_error = None
    destination.parent.mkdir(parents=True, exist_ok=True)
    for attempt in range(1, attempts + 1):
        downloaded = 0
        try:
            temporary.unlink(missing_ok=True)
            request = urllib.request.Request(
                url, headers={"User-Agent": "ACE-SWAPPING-PRO-Installer/1.0"}
            )
            with urllib.request.urlopen(request, timeout=45) as response:
                total = int(response.headers.get("Content-Length") or 0)
                with temporary.open("wb") as output:
                    while True:
                        chunk = response.read(1024 * 1024)
                        if not chunk:
                            break
                        output.write(chunk)
                        downloaded += len(chunk)
                        current_mb = downloaded / (1024 * 1024)
                        if total:
                            percent = min(100, downloaded * 100 // total)
                            total_mb = total / (1024 * 1024)
                            print(
                                f"\rDownload: {percent:3d}% ({current_mb:.1f}/{total_mb:.1f} MB)",
                                end="", flush=True,
                            )
                        else:
                            print(f"\rDownload: {current_mb:.1f} MB", end="", flush=True)
            if total and downloaded != total:
                raise IOError(f"Download incompleto: {downloaded} de {total} bytes.")
            if downloaded == 0:
                raise IOError("O servidor retornou um arquivo vazio.")
            print("", flush=True)
            temporary.replace(destination)
            return
        except Exception as exc:
            print("", flush=True)
            last_error = exc
            temporary.unlink(missing_ok=True)
            print(f"Falha no download ({attempt}/{attempts}): {exc}", flush=True)
    raise RuntimeError(f"Não foi possível baixar {url}: {last_error}")

def main():
    if os.name != "nt":
        raise SystemExit("Este instalador foi feito para Windows 10/11.")
    if sys.version_info[:2] != (3, 10) or sys.maxsize <= 2**32:
        raise SystemExit("Instale Python 3.10 de 64 bits e execute novamente.")
    APP_HOME.mkdir(parents=True, exist_ok=True)
    required_repo_files = [GHOST_DIR / "inference.py", GHOST_DIR / "app.py", GHOST_DIR / "download_weights.py"]
    if not all(p.is_file() for p in required_repo_files):
        archive = APP_HOME / "ghost-2.0.zip"
        temp = APP_HOME / "ghost-extract"
        print("Baixando o código do GHOST 2.0...", flush=True)
        download(REPO_ZIP, archive)
        shutil.rmtree(temp, ignore_errors=True)
        temp.mkdir(parents=True, exist_ok=True)
        with zipfile.ZipFile(archive) as z:
            bad_member = z.testzip()
            if bad_member:
                raise RuntimeError(f"Arquivo GHOST corrompido: {bad_member}")
            z.extractall(temp)
        roots = list(temp.glob("ghost-2.0-*"))
        if not roots:
            raise RuntimeError("O pacote GHOST baixado está vazio ou em formato inesperado.")
        shutil.rmtree(GHOST_DIR, ignore_errors=True)
        shutil.move(str(roots[0]), str(GHOST_DIR))
        archive.unlink(missing_ok=True)
        shutil.rmtree(temp, ignore_errors=True)

    # The pinned GHOST revision defines normalize_and_torch in preblending.py,
    # while the packaged app imports it from inference.py. Patch the real helper
    # to CPU and provide a compatibility re-export for the app.
    import re
    preblending = GHOST_DIR / "src" / "utils" / "preblending.py"
    if not preblending.is_file():
        raise RuntimeError("Arquivo src/utils/preblending.py não encontrado no GHOST baixado.")
    preblend_text = preblending.read_text(encoding="utf-8")
    preblend_text = preblend_text.replace("use_cuda = True", "use_cuda = False")
    preblend_text = preblend_text.replace("use_cuda=True", "use_cuda=False")
    if "def normalize_and_torch" not in preblend_text or not re.search(
        r"def normalize_and_torch\([\s\S]*?use_cuda\s*=\s*False", preblend_text
    ):
        raise RuntimeError("Não foi possível configurar normalize_and_torch para CPU em preblending.py.")
    preblending.write_text(preblend_text, encoding="utf-8")

    inference_utils = GHOST_DIR / "src" / "utils" / "inference.py"
    if not inference_utils.is_file():
        raise RuntimeError("Arquivo src/utils/inference.py não encontrado no GHOST baixado.")
    inference_text = inference_utils.read_text(encoding="utf-8")
    if "def normalize_and_torch" in inference_text:
        inference_text = inference_text.replace("use_cuda = True", "use_cuda = False")
        inference_text = inference_text.replace("use_cuda=True", "use_cuda=False")
        if not re.search(r"def normalize_and_torch\([\s\S]*?use_cuda\s*=\s*False", inference_text):
            raise RuntimeError("Não foi possível configurar normalize_and_torch para CPU em inference.py.")
    elif "from src.utils.preblending import normalize_and_torch" not in inference_text:
        inference_text += "\n\n# Compatibility export used by ACE SWAPPING PRO.\nfrom src.utils.preblending import normalize_and_torch\n"
    inference_utils.write_text(inference_text, encoding="utf-8")

    # The upstream downloader skips any non-empty companion-repository folder.
    # A previous interrupted install can therefore leave a partial EMOCA clone
    # that is never repaired on retry. Remove only incomplete companion folders
    # before invoking the upstream downloader again.
    repos_dir = GHOST_DIR / "repos"
    emoca_dir = repos_dir / "EMOCA"
    emoca_entry = emoca_dir / "gdl" / "datasets" / "ImageDatasetHelpers.py"
    if emoca_dir.exists() and not emoca_entry.is_file():
        print("EMOCA incompleto detectado; removendo para baixar novamente...", flush=True)
        shutil.rmtree(emoca_dir, ignore_errors=True)

    stylematte_dir = repos_dir / "stylematte"
    stylematte_entry = stylematte_dir / "stylematte" / "models.py"
    if stylematte_dir.exists() and not stylematte_entry.is_file():
        print("StyleMatte incompleto detectado; removendo para baixar novamente...", flush=True)
        shutil.rmtree(stylematte_dir, ignore_errors=True)

    # The pinned GHOST downloader still points its EMOCA ZIP fallback at
    # the removed "master" branch. The repository now serves release/EMOCA_v2.
    weights_script = GHOST_DIR / "download_weights.py"
    weights_text = weights_script.read_text(encoding="utf-8")
    old_emoca_zip = "https://github.com/anastasia-yaschenko/EMOCA/archive/refs/heads/master.zip"
    new_emoca_zip = "https://github.com/anastasia-yaschenko/EMOCA/archive/refs/heads/release/EMOCA_v2.zip"
    if old_emoca_zip in weights_text:
        weights_text = weights_text.replace(old_emoca_zip, new_emoca_zip)
        weights_script.write_text(weights_text, encoding="utf-8")

    video_source = PROJECT_DIR / "ghost_video.py"
    if not video_source.is_file():
        raise RuntimeError("ghost_video.py não foi encontrado no pacote.")
    shutil.copy2(video_source, GHOST_DIR / "ace_video_inference.py")

    if not PYTHON.is_file():
        run([sys.executable, "-m", "venv", VENV])

    run([PYTHON, "-m", "pip", "install", "--upgrade", "pip", "setuptools", "wheel"])
    run([PYTHON, "-m", "pip", "install", "torch==2.6.0", "torchvision==0.21.0", "--index-url", "https://download.pytorch.org/whl/cpu"])
    # Use a prebuilt Windows/Python 3.10 wheel to avoid compiling InsightFace C++ extensions.
    insightface_wheel = "https://github.com/Gourieff/Assets/raw/main/Insightface/insightface-0.7.3-cp310-cp310-win_amd64.whl"
    run([PYTHON, "-m", "pip", "install", insightface_wheel])
    run([PYTHON, "-m", "pip", "install", "-r", PROJECT_DIR / "requirements-ghost-cpu.txt"])
    lama_cache = Path.home() / ".cache" / "torch" / "hub" / "checkpoints" / "big-lama.pt"
    if lama_cache.exists() and lama_cache.stat().st_size < 10 * 1024 * 1024:
        print("Checkpoint LaMa incompleto detectado; removendo para baixar novamente...", flush=True)
        lama_cache.unlink()

    print("\nBaixando os pesos e modelos necessários. Isso pode ocupar vários GB e demorar.", flush=True)
    run([PYTHON, GHOST_DIR / "download_weights.py"], cwd=GHOST_DIR)
    required_weights = [
        GHOST_DIR / "aligner_checkpoints" / "aligner_1020_gaze_final.ckpt",
        GHOST_DIR / "blender_checkpoints" / "blender_lama.ckpt",
        GHOST_DIR / "weights" / "backbone50_1.pth",
        GHOST_DIR / "weights" / "segformer_B5_ce.onnx",
        GHOST_DIR / "repos" / "stylematte" / "stylematte" / "checkpoints" / "stylematte_synth.pth",
        lama_cache,
    ]
    missing = [str(p) for p in required_weights if not p.is_file() or p.stat().st_size < 1024]
    if missing:
        raise RuntimeError("Pesos ausentes ou incompletos:\n" + "\n".join(missing))
    # EMOCA is downloaded into repos/EMOCA, while this pinned GHOST
    # revision imports it as repos.emoca. Ensure both directories are real
    # Python packages; Windows resolves the case-only package name.
    repos_dir = GHOST_DIR / "repos"
    emoca_dir = repos_dir / "EMOCA"
    if not (emoca_dir / "gdl" / "datasets" / "ImageDatasetHelpers.py").is_file():
        raise RuntimeError("EMOCA foi baixado, mas o pacote gdl/datasets/ImageDatasetHelpers.py não foi encontrado.")
    (repos_dir / "__init__.py").write_text("# Companion repositories for GHOST.\n", encoding="utf-8")
    (emoca_dir / "__init__.py").write_text("# EMOCA package compatibility for GHOST.\n", encoding="utf-8")
    (emoca_dir / "gdl" / "__init__.py").touch()
    (emoca_dir / "gdl" / "datasets" / "__init__.py").touch()

    # The upstream checkout is named EMOCA (uppercase), while multiple
    # GHOST modules import repos.emoca (lowercase). Patch every GHOST source
    # ACE installer fix revision: EMOCA_IMPORTS_2026_12_28_2
    # file under src so no secondary import (for example src/utils/crops.py)
    # can fail after the first import has been fixed.
    src_dir = GHOST_DIR / "src"
    if not src_dir.is_dir():
        raise RuntimeError("Pasta src não encontrada no GHOST.")
    patched_imports = []
    for source_file in src_dir.rglob("*.py"):
        source_text = source_file.read_text(encoding="utf-8")
        fixed_text = source_text.replace("repos.emoca", "repos.EMOCA")
        if fixed_text != source_text:
            source_file.write_text(fixed_text, encoding="utf-8")
            patched_imports.append(str(source_file.relative_to(GHOST_DIR)))
    if patched_imports:
        print("Imports EMOCA corrigidos em: " + ", ".join(patched_imports), flush=True)
    else:
        # Idempotent retry: the source may already have been patched by an
        # earlier installation attempt. Verify there are no lowercase imports
        # left instead of treating an already-correct tree as a failure.
        remaining = []
        for source_file in src_dir.rglob("*.py"):
            if "repos.emoca" in source_file.read_text(encoding="utf-8"):
                remaining.append(str(source_file.relative_to(GHOST_DIR)))
        if remaining:
            raise RuntimeError("Não foi possível corrigir imports EMOCA em: " + ", ".join(remaining))
        print("Imports EMOCA já estavam corrigidos; continuando a instalação.", flush=True)

    # GHOST's inference app imports BlenderModule from train_blender.py.
    # Upstream imports Weights & Biases unconditionally even though inference
    # never uses its training logger. We intentionally omit wandb from this
    # CPU inference environment (its telemetry stack conflicts with MediaPipe's
    # protobuf<5 requirement), so remove only the two training-only imports.
    # Keep this patch idempotent for users retrying a failed installation.
    train_blender = GHOST_DIR / "train_blender.py"
    if not train_blender.is_file():
        raise RuntimeError("Arquivo train_blender.py não encontrado no GHOST.")
    train_blender_text = train_blender.read_text(encoding="utf-8")
    train_blender_text = train_blender_text.replace("\\nimport wandb\\n", "\\n")
    train_blender_text = train_blender_text.replace(
        "\\nfrom lightning.pytorch.loggers import WandbLogger\\n", "\\n"
    )
    if "import wandb" in train_blender_text or "from lightning.pytorch.loggers import WandbLogger" in train_blender_text:
        raise RuntimeError("Não foi possível desativar imports de treinamento do WandB no GHOST.")
    train_blender.write_text(train_blender_text, encoding="utf-8")

    # Remove stale training/telemetry packages left by older installers.
    # wandb is not used for inference and its recent OpenTelemetry stack
    # requires protobuf>=5, conflicting with MediaPipe 0.10.21 (<5).
    run([
        PYTHON, "-m", "pip", "uninstall", "-y",
        "wandb",
        "opentelemetry-proto",
        "opentelemetry-exporter-otlp-proto-common",
        "opentelemetry-exporter-otlp-proto-grpc",
        "opentelemetry-exporter-otlp-proto-http",
        "opentelemetry-sdk",
        "opentelemetry-semantic-conventions",
    ], cwd=GHOST_DIR)

    # Reinstall the API explicitly: uninstalling stale exporters can leave an
    # incomplete opentelemetry namespace in environments from failed retries.
    # FastAPI/Gradio import opentelemetry.context during startup.
    run([PYTHON, "-m", "pip", "install", "--upgrade", "opentelemetry-api>=1.20,<2"], cwd=GHOST_DIR)

    # Import the exact module that previously failed, not only the GUI app.
    smoke_test = (
        "from opentelemetry import context as otel_context; "
        "assert otel_context is not None; "
        "import torch; "
        "assert not torch.cuda.is_available(); "
        "import train_blender; "
        "assert hasattr(train_blender, 'BlenderModule'); "
        "from repos.EMOCA.gdl.datasets.ImageDatasetHelpers import bbox2point; "
        "import app; "
        "assert hasattr(app, 'GhostPipeline'); "
        "from src.utils.inference import normalize_and_torch; "
        "import inspect; "
        "assert inspect.signature(normalize_and_torch).parameters['use_cuda'].default is False; "
        "print('GHOST CPU + EMOCA import OK')"
    )
    run([PYTHON, "-c", smoke_test], cwd=GHOST_DIR)
    run([PYTHON, "-m", "pip", "check"], cwd=GHOST_DIR)
    print("\nInstalação concluída. Abra o ACE SWAPPING PRO e selecione 'Cabeça + cabelo'.", flush=True)

if __name__ == "__main__":
    main()
