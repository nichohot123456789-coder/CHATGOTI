import os, sys, threading, queue, subprocess, urllib.request, webbrowser
from pathlib import Path
import tkinter as tk
from tkinter import ttk, filedialog, messagebox

APP = "ACE SWAPPING PRO"
# Impede que subprocessos auxiliares abram janelas de terminal no Windows.
NO_CONSOLE_WINDOW = subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0
MODEL_URL = "https://huggingface.co/CountFloyd/deepfake/resolve/main/inswapper_128.onnx"

def resource_dir():
    return Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent))

def get_ffmpeg():
    try:
        import imageio_ffmpeg
        return imageio_ffmpeg.get_ffmpeg_exe()
    except Exception:
        return "ffmpeg"

class FaceEngine:
    def __init__(self, status):
        import cv2
        import onnxruntime as ort
        import insightface
        from insightface.app import FaceAnalysis
        self.cv2, self.status = cv2, status
        model_dir = Path.home() / ".ace_swapping_pro" / "models"
        model_dir.mkdir(parents=True, exist_ok=True)
        model_path = model_dir / "inswapper_128.onnx"
        self.model_path = model_path
        # inswapper_128.onnx is a 554 MB file. Never trust a partial download
        # as an installed model; interrupted downloads are retried on next launch.
        minimum_model_size = 500 * 1024 * 1024
        if model_path.exists() and model_path.stat().st_size < minimum_model_size:
            model_path.unlink()
        if not model_path.exists():
            temporary = model_path.with_suffix(".onnx.part")
            last_error = None
            for attempt in range(1, 4):
                try:
                    self.status(f"Baixando modelo de troca de rosto (tentativa {attempt}/3)...")
                    temporary.unlink(missing_ok=True)
                    downloaded = 0
                    with urllib.request.urlopen(MODEL_URL, timeout=60) as response:
                        expected = int(response.headers.get("Content-Length") or 0)
                        if expected and expected < minimum_model_size:
                            raise RuntimeError("O servidor retornou um arquivo menor que o modelo esperado.")
                        with temporary.open("wb") as output:
                            while True:
                                chunk = response.read(1024 * 1024)
                                if not chunk:
                                    break
                                output.write(chunk)
                                downloaded += len(chunk)
                                if expected:
                                    percent = min(100, downloaded * 100 // expected)
                                    self.status(f"Baixando modelo de troca de rosto: {percent}%")
                    if downloaded < minimum_model_size or (expected and downloaded != expected):
                        raise RuntimeError(f"Download incompleto: {downloaded} bytes recebidos.")
                    temporary.replace(model_path)
                    break
                except Exception as exc:
                    last_error = exc
                    temporary.unlink(missing_ok=True)
                    if attempt == 3:
                        raise RuntimeError(f"Não foi possível baixar o modelo inswapper_128.onnx: {last_error}")

        available = ort.get_available_providers()
        # DirectML usa a API DirectX 12 e nao exige instalar CUDA/cuDNN.
        # A GTX 1060 e placas DX12 podem usar esse caminho; CPU fica como fallback.
        if os.name == "nt" and "DmlExecutionProvider" in available:
            try:
                self.status("Testando aceleracao da GPU (DirectML)...")
                providers = ["DmlExecutionProvider", "CPUExecutionProvider"]
                gpu_app = FaceAnalysis(name="buffalo_l", providers=providers)
                gpu_app.prepare(ctx_id=0, det_size=(640, 640))
                gpu_swapper = insightface.model_zoo.get_model(
                    str(model_path), download=False, providers=providers
                )
                # A sessao do modelo deve manter o provider DirectML ativo.
                active = set()
                for model in getattr(gpu_app, "models", {}).values():
                    session = getattr(model, "session", None)
                    if session is not None:
                        active.update(session.get_providers())
                swap_session = getattr(gpu_swapper, "session", None)
                if swap_session is not None:
                    active.update(swap_session.get_providers())
                if "DmlExecutionProvider" not in active:
                    raise RuntimeError("DirectML nao foi ativado nas sessoes ONNX.")
                self.app, self.swapper = gpu_app, gpu_swapper
                self.device = "GPU (DirectML)"
                self.status("GPU ativada via DirectML. CPU disponivel como fallback.")
                return
            except Exception as exc:
                self.status("GPU indisponivel; alternando para CPU: " + str(exc)[:180])

        self.status("Inicializando IA na CPU...")
        self.app = FaceAnalysis(name="buffalo_l", providers=["CPUExecutionProvider"])
        self.app.prepare(ctx_id=-1, det_size=(640, 640))
        self.swapper = insightface.model_zoo.get_model(
            str(model_path), download=False, providers=["CPUExecutionProvider"]
        )
        self.device = "CPU"
        self.status("IA pronta em CPU.")

    def _activate_cpu(self):
        import insightface
        from insightface.app import FaceAnalysis
        self.status("A GPU falhou durante a inferencia; alternando para CPU...")
        self.app = FaceAnalysis(name="buffalo_l", providers=["CPUExecutionProvider"])
        self.app.prepare(ctx_id=-1, det_size=(640, 640))
        self.swapper = insightface.model_zoo.get_model(
            str(self.model_path), download=False, providers=["CPUExecutionProvider"]
        )
        self.device = "CPU"
        self.status("Continuando o trabalho em CPU.")

    def source_face(self, path):
        img = self.cv2.imread(path)
        if img is None:
            raise RuntimeError("Não foi possível abrir a foto do rosto.")
        try:
            faces = self.app.get(img)
        except Exception:
            if self.device != "GPU (DirectML)":
                raise
            self._activate_cpu()
            faces = self.app.get(img)
        if not faces:
            raise RuntimeError("Nenhum rosto foi encontrado na foto escolhida.")
        return faces[0]

    def swap_image(self, source_path, target_path, output_path, cancel):
        source = self.source_face(source_path)
        target = self.cv2.imread(target_path)
        if target is None:
            raise RuntimeError("Não foi possível abrir a imagem de destino.")
        try:
            faces = self.app.get(target)
            if not faces:
                raise RuntimeError("Nenhum rosto foi encontrado na imagem de destino.")
            if cancel.is_set():
                return
            result = self.swapper.get(target, faces[0], source, paste_back=True)
        except Exception:
            if self.device != "GPU (DirectML)":
                raise
            self._activate_cpu()
            source = self.source_face(source_path)
            faces = self.app.get(target)
            if not faces:
                raise RuntimeError("Nenhum rosto foi encontrado na imagem de destino.")
            if cancel.is_set():
                return
            result = self.swapper.get(target, faces[0], source, paste_back=True)
        if cancel.is_set():
            return
        if not self.cv2.imwrite(output_path, result):
            raise RuntimeError("Falha ao salvar o JPG.")
        
    def swap_video(self, source_path, video_path, output_path, cancel, progress):
        source = self.source_face(source_path)
        cap = self.cv2.VideoCapture(video_path)
        if not cap.isOpened():
            raise RuntimeError("Não foi possível abrir o vídeo.")
        fps = cap.get(self.cv2.CAP_PROP_FPS) or 25
        width = int(cap.get(self.cv2.CAP_PROP_FRAME_WIDTH))
        height = int(cap.get(self.cv2.CAP_PROP_FRAME_HEIGHT))
        total = int(cap.get(self.cv2.CAP_PROP_FRAME_COUNT)) or 0
        temp = str(Path(output_path).with_name(Path(output_path).stem + "_sem_audio.mp4"))
        writer = self.cv2.VideoWriter(temp, self.cv2.VideoWriter_fourcc(*"mp4v"), fps, (width, height))
        if not writer.isOpened():
            cap.release()
            raise RuntimeError("Não foi possível criar o vídeo de saída.")
        count = 0
        try:
            while not cancel.is_set():
                ok, frame = cap.read()
                if not ok:
                    break
                try:
                    faces = self.app.get(frame)
                    if faces:
                        frame = self.swapper.get(frame, faces[0], source, paste_back=True)
                except Exception:
                    if self.device != "GPU (DirectML)":
                        raise
                    self._activate_cpu()
                    source = self.source_face(source_path)
                    faces = self.app.get(frame)
                    if faces:
                        frame = self.swapper.get(frame, faces[0], source, paste_back=True)
                writer.write(frame)
                count += 1
                if total:
                    progress(min(95, int(count * 95 / total)), f"Processando vídeo: {count}/{total} quadros")
        finally:
            cap.release()
            writer.release()
        if cancel.is_set():
            Path(temp).unlink(missing_ok=True)
            return
        self.status("Restaurando áudio original...")
        cmd = [get_ffmpeg(), "-y", "-i", temp, "-i", video_path, "-map", "0:v:0", "-map", "1:a?", "-c:v", "copy", "-c:a", "aac", "-shortest", output_path]
        try:
            subprocess.run(cmd, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, creationflags=NO_CONSOLE_WINDOW)
        except Exception as exc:
            Path(output_path).unlink(missing_ok=True)
            raise RuntimeError("Não foi possível finalizar o MP4 e restaurar o áudio original. Verifique se o FFmpeg está disponível e se o vídeo de origem é válido. O resultado incompleto não foi marcado como concluído.") from exc
        else:
            Path(temp).unlink(missing_ok=True)

class App:
    def __init__(self, root):
        self.root = root
        root.title(APP)
        root.geometry("920x600")
        root.minsize(800, 540)
        self.source = tk.StringVar()
        self.target = tk.StringVar()
        self.mode = tk.StringVar(value="image")
        self.status = tk.StringVar(value="Pronto. Escolha o modo e os arquivos.")
        self.events = queue.Queue()
        self.cancel_event = threading.Event()
        self.busy = False
        self.engine = None
        self.job_source = ""
        self.job_target = ""
        self.job_mode = "image"
        self.build()
        root.after(150, self.poll)

    def build(self):
        outer = ttk.Frame(self.root, padding=22)
        outer.pack(fill="both", expand=True)
        ttk.Label(outer, text=APP, font=("Segoe UI", 22, "bold")).pack(anchor="w")
        ttk.Label(outer, text="Troca de rosto em imagens e vídeos", font=("Segoe UI", 10)).pack(anchor="w", pady=(0, 18))
        modes = ttk.LabelFrame(outer, text="Tipo de trabalho", padding=12)
        modes.pack(fill="x", pady=6)
        ttk.Radiobutton(modes, text="Imagem → imagem (JPG)", variable=self.mode, value="image").pack(anchor="w")
        ttk.Radiobutton(modes, text="Imagem → vídeo (MP4)", variable=self.mode, value="video").pack(anchor="w")
        ttk.Radiobutton(modes, text="Cabeça + cabelo → imagem (CPU, local)", variable=self.mode, value="head").pack(anchor="w")
        ttk.Radiobutton(modes, text="Cabeça + cabelo → vídeo MP4 (CPU, local)", variable=self.mode, value="head_video").pack(anchor="w")
        files = ttk.LabelFrame(outer, text="Arquivos", padding=12)
        files.pack(fill="x", pady=10)
        self.file_row(files, "Foto com o rosto:", self.source, self.pick_source)
        self.file_row(files, "Imagem/vídeo de destino:", self.target, self.pick_target)
        self.progress = ttk.Progressbar(outer, mode="determinate", maximum=100)
        self.progress.pack(fill="x", pady=(15, 4))
        ttk.Label(outer, textvariable=self.status, wraplength=660).pack(anchor="w", pady=5)
        actions = ttk.Frame(outer)
        actions.pack(fill="x", pady=18)
        self.start_btn = ttk.Button(actions, text="Iniciar troca", command=self.start)
        self.start_btn.pack(side="left")
        self.cancel_btn = ttk.Button(actions, text="Cancelar", command=self.cancel, state="disabled")
        self.cancel_btn.pack(side="left", padx=8)
        ttk.Button(actions, text="Novo trabalho", command=self.new_job).pack(side="left")
        ttk.Label(outer, text="Use somente imagens e vídeos com autorização das pessoas retratadas.", foreground="#666").pack(anchor="w", side="bottom")

    def file_row(self, parent, label, var, command):
        row = ttk.Frame(parent)
        row.pack(fill="x", pady=7)
        ttk.Label(row, text=label, width=22).pack(side="left")
        ttk.Entry(row, textvariable=var).pack(side="left", fill="x", expand=True, padx=6)
        ttk.Button(row, text="Procurar...", command=command).pack(side="right")

    def pick_source(self):
        p = filedialog.askopenfilename(filetypes=[("Imagens", "*.jpg *.jpeg *.png *.webp")])
        if p: self.source.set(p)

    def pick_target(self):
        types = [("Vídeos", "*.mp4 *.mov *.avi *.mkv")] if self.mode.get() in ("video", "head_video") else [("Imagens", "*.jpg *.jpeg *.png *.webp")]
        p = filedialog.askopenfilename(filetypes=types)
        if p: self.target.set(p)

    def status_cb(self, msg):
        self.events.put(("status", msg))

    def progress_cb(self, value, msg):
        self.events.put(("progress", (value, msg)))

    def start(self):
        if self.busy: return
        if not self.source.get() or not Path(self.source.get()).is_file():
            messagebox.showerror(APP, "Escolha uma foto válida com o rosto.")
            return
        if not self.target.get() or not Path(self.target.get()).is_file():
            messagebox.showerror(APP, "Escolha um arquivo de destino válido.")
            return
        ext = ".mp4" if self.mode.get() in ("video", "head_video") else ".jpg"
        out = filedialog.asksaveasfilename(defaultextension=ext, initialfile="resultado" + ext, filetypes=[("JPG", "*.jpg")] if ext == ".jpg" else [("MP4", "*.mp4")])
        if not out: return
        self.job_source = self.source.get()
        self.job_target = self.target.get()
        self.job_mode = self.mode.get()
        self.cancel_event.clear()
        self.busy = True
        self.start_btn.configure(state="disabled")
        self.cancel_btn.configure(state="normal")
        self.progress["value"] = 0
        threading.Thread(target=self.worker, args=(out, self.job_source, self.job_target, self.job_mode), daemon=True).start()

    def worker(self, output, source, target, mode):
        try:
            if self.cancel_event.is_set(): raise InterruptedError()
            if mode == "head":
                self.run_head_swap_cpu(output, source, target)
            elif mode == "head_video":
                self.run_head_video_cpu(output, source, target)
            else:
                if self.engine is None:
                    self.engine = FaceEngine(self.status_cb)
                if mode == "image":
                    self.status_cb("Trocando rosto na imagem...")
                    self.engine.swap_image(source, target, output, self.cancel_event)
                else:
                    self.engine.swap_video(source, target, output, self.cancel_event, self.progress_cb)
            if self.cancel_event.is_set():
                self.events.put(("cancelled", None))
            else:
                self.events.put(("done", output))
        except InterruptedError:
            self.events.put(("cancelled", None))
        except Exception as e:
            self.events.put(("error", str(e)))

    def cancel(self):
        if self.busy:
            self.cancel_event.set()
            self.status.set("Cancelamento solicitado; aguardando a etapa atual terminar...")

    def new_job(self):
        if self.busy:
            messagebox.showinfo(APP, "Aguarde ou cancele o processamento antes de iniciar outro trabalho.")
            return
        self.source.set("")
        self.target.set("")
        self.progress["value"] = 0
        self.status.set("Novo trabalho pronto.")

    def run_head_swap_cpu(self, output, source, target):
        ghost_dir = Path.home() / ".ace_swapping_pro" / "ghost-2.0"
        ghost_python = ghost_dir / ".venv" / "Scripts" / "python.exe"
        inference = ghost_dir / "inference.py"
        if not ghost_python.is_file() or not inference.is_file():
            raise RuntimeError("Módulo local não instalado. Execute INSTALAR_CABECA_CPU.bat primeiro.")
        self.status_cb("Carregando GHOST 2.0 em modo CPU. A primeira execução pode demorar...")
        log_path = Path(output).with_suffix(".ghost-log.txt")
        env = os.environ.copy()
        env["CUDA_VISIBLE_DEVICES"] = ""
        env["OMP_NUM_THREADS"] = str(max(1, (os.cpu_count() or 2) - 1))
        env["MKL_NUM_THREADS"] = env["OMP_NUM_THREADS"]
        command = [str(ghost_python), str(inference), "--source", source, "--target", target, "--save_path", output, "--no_enhancer"]
        with open(log_path, "w", encoding="utf-8", errors="replace") as log:
            process = subprocess.Popen(command, cwd=str(ghost_dir), env=env, stdout=log, stderr=subprocess.STDOUT, creationflags=NO_CONSOLE_WINDOW)
            while process.poll() is None:
                if self.cancel_event.wait(1):
                    process.terminate()
                    try:
                        process.wait(timeout=10)
                    except subprocess.TimeoutExpired:
                        process.kill()
                        process.wait()
                    Path(output).unlink(missing_ok=True)
                    raise InterruptedError()
                self.progress_cb(10, "GHOST 2.0 processando cabeça e cabelo na CPU...")
        if process.returncode != 0:
            details = log_path.read_text(encoding="utf-8", errors="replace")[-3500:]
            raise RuntimeError("Falha na troca de cabeça/cabelo.\n" + details)
        if not Path(output).is_file() or Path(output).stat().st_size == 0:
            raise RuntimeError("O GHOST terminou sem gerar a imagem de saída.")
        import cv2
        check_image = cv2.imread(output)
        if check_image is None:
            Path(output).unlink(missing_ok=True)
            raise RuntimeError("O GHOST gerou um arquivo de imagem inválido. Confira o log da instalação.")
        log_path.unlink(missing_ok=True)


    def run_head_video_cpu(self, output, source, target):
        ghost_dir = Path.home() / ".ace_swapping_pro" / "ghost-2.0"
        ghost_python = ghost_dir / ".venv" / "Scripts" / "python.exe"
        processor = ghost_dir / "ace_video_inference.py"
        if not ghost_python.is_file() or not processor.is_file():
            raise RuntimeError("Módulo GHOST de vídeo não instalado. Execute INSTALAR_CABECA_CPU.bat novamente.")
        temp = Path(output).with_name(Path(output).stem + "_sem_audio.mp4")
        log_path = Path(output).with_suffix(".ghost-video-log.txt")
        env = os.environ.copy()
        env["CUDA_VISIBLE_DEVICES"] = ""
        env["OMP_NUM_THREADS"] = str(max(1, (os.cpu_count() or 2) - 1))
        env["MKL_NUM_THREADS"] = env["OMP_NUM_THREADS"]
        command = [str(ghost_python), str(processor), "--source", source, "--target", target, "--save_path", str(temp)]
        try:
            with open(log_path, "w", encoding="utf-8", errors="replace") as log:
                process = subprocess.Popen(command, cwd=str(ghost_dir), env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, encoding="utf-8", errors="replace", bufsize=1, creationflags=NO_CONSOLE_WINDOW)
                lines = queue.Queue()
                def read_output():
                    try:
                        for item in process.stdout:
                            lines.put(item)
                    finally:
                        lines.put(None)
                threading.Thread(target=read_output, daemon=True).start()
                stream_done = False
                while process.poll() is None or not stream_done:
                    if self.cancel_event.wait(0.15):
                        process.terminate()
                        try: process.wait(timeout=10)
                        except subprocess.TimeoutExpired:
                            process.kill()
                            process.wait()
                        raise InterruptedError()
                    try:
                        line = lines.get_nowait()
                    except queue.Empty:
                        continue
                    if line is None:
                        stream_done = True
                    else:
                        log.write(line)
                        log.flush()
                        if line.startswith("FRAME_PROGRESS:"):
                            _, current, total = line.strip().split(":")
                            percent = int(int(current) * 90 / max(1, int(total)))
                            self.progress_cb(percent, f"GHOST cabeça + cabelo: quadro {current}/{total}")
                if process.returncode != 0:
                    details = log_path.read_text(encoding="utf-8", errors="replace")[-3500:]
                    raise RuntimeError("Falha no processamento GHOST de vídeo.\\n" + details)
            if self.cancel_event.is_set():
                raise InterruptedError()
            self.status_cb("Restaurando áudio original e finalizando MP4...")
            cmd = [get_ffmpeg(), "-y", "-i", str(temp), "-i", target, "-map", "0:v:0", "-map", "1:a?", "-c:v", "copy", "-c:a", "aac", "-shortest", output]
            try:
                subprocess.run(cmd, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, creationflags=NO_CONSOLE_WINDOW)
            except Exception as exc:
                Path(output).unlink(missing_ok=True)
                raise RuntimeError("Não foi possível finalizar o MP4 e restaurar o áudio original. Verifique se o FFmpeg está disponível e se o vídeo de origem é válido. Nenhum resultado sem áudio foi marcado como concluído.") from exc
            else:
                temp.unlink(missing_ok=True)
            log_path.unlink(missing_ok=True)
            if not Path(output).is_file() or Path(output).stat().st_size == 0:
                raise RuntimeError("O processamento terminou sem gerar um MP4 válido.")
            import cv2
            check_video = cv2.VideoCapture(str(output))
            valid_video = check_video.isOpened() and check_video.read()[0]
            check_video.release()
            if not valid_video:
                raise RuntimeError("O arquivo MP4 gerado não pode ser lido.")
        except Exception:
            temp.unlink(missing_ok=True)
            Path(output).unlink(missing_ok=True)
            raise

    def poll(self):
        try:
            while True:
                kind, value = self.events.get_nowait()
                if kind == "status": self.status.set(value)
                elif kind == "progress":
                    percent, msg = value
                    self.progress["value"] = percent
                    self.status.set(msg)
                elif kind in ("done", "cancelled", "error"):
                    self.busy = False
                    self.start_btn.configure(state="normal")
                    self.cancel_btn.configure(state="disabled")
                    if kind == "done":
                        self.progress["value"] = 100
                        self.status.set("Concluído: " + value)
                        messagebox.showinfo(APP, "Arquivo salvo em:\n" + value)
                    elif kind == "cancelled":
                        self.status.set("Processamento cancelado.")
                    else:
                        self.status.set("Erro: " + value)
                        messagebox.showerror(APP, value)
        except queue.Empty:
            pass
        self.root.after(150, self.poll)

def main():
    root = tk.Tk()
    try:
        ttk.Style().theme_use("vista")
    except Exception:
        pass
    App(root)
    root.mainloop()

if __name__ == "__main__":
    main()
