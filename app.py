import os, sys, threading, queue, subprocess, urllib.request, webbrowser
from pathlib import Path
import tkinter as tk
from tkinter import ttk, filedialog, messagebox

APP = "ACE SWAPPING PRO"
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
        import insightface
        from insightface.app import FaceAnalysis
        self.cv2, self.status = cv2, status
        model_dir = Path.home() / ".ace_swapping_pro" / "models"
        model_dir.mkdir(parents=True, exist_ok=True)
        model_path = model_dir / "inswapper_128.onnx"
        if not model_path.exists():
            self.status("Baixando modelo de troca de rosto (primeira execução)...")
            urllib.request.urlretrieve(MODEL_URL, model_path)
        self.status("Inicializando IA (modo CPU compatível)...")
        self.app = FaceAnalysis(name="buffalo_l", providers=["CPUExecutionProvider"])
        self.app.prepare(ctx_id=-1, det_size=(640, 640))
        self.swapper = insightface.model_zoo.get_model(str(model_path), download=False, providers=["CPUExecutionProvider"])

    def source_face(self, path):
        img = self.cv2.imread(path)
        if img is None:
            raise RuntimeError("Não foi possível abrir a foto do rosto.")
        faces = self.app.get(img)
        if not faces:
            raise RuntimeError("Nenhum rosto foi encontrado na foto escolhida.")
        return faces[0]

    def swap_image(self, source_path, target_path, output_path, cancel):
        source = self.source_face(source_path)
        target = self.cv2.imread(target_path)
        if target is None:
            raise RuntimeError("Não foi possível abrir a imagem de destino.")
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
            subprocess.run(cmd, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        except Exception:
            # Alguns vídeos não têm áudio ou o FFmpeg pode falhar: preserva o vídeo processado.
            Path(temp).replace(output_path)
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
        ttk.Button(actions, text="Troca de cabeça + cabelo (grátis online)", command=self.open_head_hair_mode).pack(side="left", padx=8)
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
        types = [("Imagens", "*.jpg *.jpeg *.png *.webp")] if self.mode.get() == "image" else [("Vídeos", "*.mp4 *.mov *.avi *.mkv")]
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
        ext = ".jpg" if self.mode.get() == "image" else ".mp4"
        out = filedialog.asksaveasfilename(defaultextension=ext, initialfile="resultado" + ext, filetypes=[("JPG", "*.jpg")] if ext == ".jpg" else [("MP4", "*.mp4")])
        if not out: return
        self.cancel_event.clear()
        self.busy = True
        self.start_btn.configure(state="disabled")
        self.cancel_btn.configure(state="normal")
        self.progress["value"] = 0
        threading.Thread(target=self.worker, args=(out,), daemon=True).start()

    def worker(self, output):
        try:
            if self.engine is None:
                self.engine = FaceEngine(self.status_cb)
            if self.cancel_event.is_set(): raise InterruptedError()
            if self.mode.get() == "image":
                self.status_cb("Trocando rosto na imagem...")
                self.engine.swap_image(self.source.get(), self.target.get(), output, self.cancel_event)
            else:
                self.engine.swap_video(self.source.get(), self.target.get(), output, self.cancel_event, self.progress_cb)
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

    def open_head_hair_mode(self):
        if self.busy:
            messagebox.showinfo(APP, "Aguarde ou cancele o processamento atual antes de abrir a troca de cabeça.")
            return
        messagebox.showinfo(
            APP,
            "A troca de cabeça e cabelo usa GPU gratuita na nuvem Hugging Face.\n\n"
            "A página abrirá no navegador. Envie nela a foto de referência (cabeça/cabelo) "
            "e a imagem de destino. O resultado será gerado na página.\n\n"
            "A modalidade gratuita tem fila e cota diária limitada; não há cobrança automática "
            "neste aplicativo. O processamento é externo: as imagens serão enviadas ao serviço. "
            "O modelo é indicado para uso não comercial. Use somente imagens com autorização."
        )
        webbrowser.open("https://huggingface.co/spaces/hugging-apps/bfs-best-face-swap")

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
