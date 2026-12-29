"""Interface desktop para configuração e processamento do relatório mensal."""
import os
import queue
import threading
import tkinter as tk
from pathlib import Path
from tkinter import filedialog, messagebox, ttk

from .api import REDIRECT, SAVED, load_config
from .fluxo import run


def main():
    root = tk.Tk()
    root.title("Busca Olist  |  Telefones dos pedidos")
    root.configure(bg="#f2f6fa")
    root.resizable(False, False)
    style = ttk.Style()
    style.theme_use("clam")
    style.configure(".", font=("Segoe UI", 10))
    style.configure("TButton", padding=(12, 8), background="#e6eff5", foreground="#1c3c54", borderwidth=0)
    style.configure("Main.TButton", background="#087367", foreground="white", font=("Segoe UI", 11, "bold"))
    style.map("Main.TButton", background=[("disabled", "#849fa6"), ("active", "#0b6259")])
    style.configure("TCheckbutton", background="white")
    style.configure("TProgressbar", background="#087367", troughcolor="#e3edf4")
    white = "#ffffff"

    def panel(parent, bg):
        x = tk.Frame(parent, bg=bg, padx=24, pady=16)
        x.pack(fill="x")
        return x

    def label(parent, text, bold=0, size=10, fg="#203e54"):
        l = tk.Label(parent, text=text, font=("Segoe UI", size, "bold" if bold else "normal"), anchor="w",
                   justify="left", bg=parent["bg"], fg=fg, wraplength=550)
        l.pack(fill="x", pady=2)
        return l
    top = panel(root, "#173753")
    label(top, "Telefones dos pedidos", 1, 17, "white")
    label(top, "Consulta de contatos no Olist ERP", 0, 10, "#d2e8f5")
    body = panel(root, white)
    label(body, "Relatório mensal", 1, 11)
    label(body, "O programa lê a primeira aba e salva uma cópia na mesma pasta.")
    filename = tk.StringVar()
    pick = tk.Frame(body, bg=white)
    pick.pack(fill="x", pady=7)

    def choose():
        p = filedialog.askopenfilename(filetypes=[("Relatório", "*.xlsx *.xls *.csv")])
        if p:
            filename.set(p)
    entry = ttk.Entry(pick, textvariable=filename, width=52)
    entry.pack(side="left", fill="x", expand=True, ipady=5)
    select = ttk.Button(pick, text="Escolher arquivo", command=choose)
    select.pack(side="right", padx=(8, 0))
    client, secret, col, line = [tk.StringVar() for _ in range(4)]
    keep = tk.BooleanVar(value=SAVED.exists())

    def config():
        d = tk.Toplevel(root)
        d.title("Configurar Olist")
        d.transient(root)
        d.grab_set()
        b = panel(d, white)
        label(b, "Aplicativo de leitura de contatos", 1, 12)
        label(b, "Use esta URL de redirecionamento no cadastro do aplicativo.")
        url = ttk.Entry(b, width=54)
        url.insert(0, REDIRECT)
        url.configure(state="readonly")
        url.pack(fill="x", pady=4)
        for text, v in [("Client ID", client), ("Client Secret", secret)]:
            label(b, text, 1)
            ttk.Entry(b, textvariable=v, show="*" if v == secret else "").pack(fill="x", pady=4)
        ttk.Checkbutton(b, text="Lembrar as chaves neste perfil do Windows após o primeiro uso", variable=keep).pack(pady=7)

        def forget():
            try:
                SAVED.unlink(missing_ok=True)
            except OSError:
                messagebox.showerror("Chaves", "Não foi possível remover as chaves locais.", parent=d)
                return
            client.set("")
            secret.set("")
            keep.set(False)
            state.configure(text="Configure o aplicativo antes da primeira consulta.")
            d.destroy()

        def apply():
            if bool(client.get().strip()) != bool(secret.get().strip()):
                messagebox.showwarning("Chaves", "Preencha as duas chaves.", parent=d)
                return
            if not keep.get() and SAVED.exists():
                if not client.get().strip():
                    client.set(load_config()[0])
                    secret.set(load_config()[1])
                SAVED.unlink(missing_ok=True)
            state.configure(text="Configuração disponível." if client.get() or SAVED.exists() else "Configure o aplicativo.")
            d.destroy()
        ttk.Button(b, text="Esquecer chaves", command=forget).pack(side="left")
        ttk.Button(b, text="Aplicar", style="Main.TButton", command=apply).pack(side="right")

    def adjust():
        d = tk.Toplevel(root)
        d.title("Ajustes do relatório")
        d.transient(root)
        d.grab_set()
        b = panel(d, white)
        label(b, "Deixe ambos vazios para identificação automática.", 1)
        for title, var in [("Coluna dos nomes (ex. A)", col), ("Linha dos títulos (ex. 1)", line)]:
            label(b, title)
            ttk.Entry(b, textvariable=var).pack(fill="x", pady=5)
        ttk.Button(b, text="Aplicar", command=d.destroy).pack()
    options = tk.Frame(body, bg=white)
    options.pack(fill="x", pady=6)
    cfg = ttk.Button(options, text="Configurar Olist", command=config)
    cfg.pack(side="left")
    adj = ttk.Button(options, text="Ajustes do relatório", command=adjust)
    adj.pack(side="left", padx=7)
    state = label(body, "Chaves salvas neste perfil." if SAVED.exists() else "Configure o aplicativo antes da primeira consulta.", fg="#41637c")
    foot = panel(root, "#f2f6fa")
    status = label(foot, "Somente cadastros com nome único recebem uma sugestão.", 1)
    progress = ttk.Progressbar(foot, mode="indeterminate", length=550)
    progress.pack(fill="x", pady=(6, 12))
    q = queue.Queue()
    stop = threading.Event()

    def busy(active):
        for button in (start, test, cfg, adj, select, entry):
            button.configure(state="disabled" if active else "normal")
        cancel.configure(state="normal" if active else "disabled")
        if active:
            progress.start(12)
        else:
            progress.stop()

    def launch(demo=False):
        if demo:
            dest = filedialog.askdirectory(title="Onde salvar o exemplo fictício?")
            if not dest:
                return
            path = Path(dest) / "Exemplo.xlsx"
        else:
            path = Path(filename.get().strip().strip('"'))
            if not path.is_file():
                choose()
                path = Path(filename.get())
                if not path.is_file():
                    return
        busy(True)
        stop.clear()
        threading.Thread(target=run, args=(q, stop, path, demo, "" if demo else col.get().strip(),
              "" if demo else line.get().strip(), client.get().strip(), secret.get().strip(), keep.get()), daemon=True).start()

    def poll():
        while not q.empty():
            typ, p = q.get()
            if typ == "status":
                status.configure(text=p)
            elif typ == "confirm":
                p[0].put(messagebox.askyesno("Conferir relatório", p[1]))
            elif typ == "error":
                busy(False)
                status.configure(text="Consulta interrompida.")
                messagebox.showwarning("Busca Olist", p)
            else:
                busy(False)
                path, n, k, extra = p
                status.configure(text=f"{k} sugestões em {n} linhas. Confira a coluna Conferência.")
                if SAVED.exists():
                    state.configure(text="Chaves salvas neste perfil.")
                if messagebox.askyesno("Relatório salvo", f"{path}\n\n{k} sugestões e {n - k} linhas sem sugestão. Confirme a identidade antes de usar os números.{extra}\n\nAbrir o arquivo?") and os.name == "nt":
                    try:
                        os.startfile(str(path))
                    except OSError:
                        messagebox.showinfo("Arquivo salvo", str(path))
        root.after(120, poll)
    start = ttk.Button(foot, text="Buscar telefones e salvar", style="Main.TButton", command=launch)
    start.pack(side="left")
    test = ttk.Button(foot, text="Testar sem login", command=lambda: launch(True))
    test.pack(side="left", padx=8)
    cancel = ttk.Button(foot, text="Cancelar", state="disabled", command=stop.set)
    cancel.pack(side="right")
    poll()
    root.mainloop()


if __name__ == "__main__":
    main()
