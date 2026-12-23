"""Graphical setup of the same offline/online Ubuntu kit; no root GUI."""
import os, shutil, subprocess, threading, queue, sys, tkinter as tk
from tkinter import ttk,messagebox
from pathlib import Path
PAYLOAD=Path(__file__).resolve().parent/"payload"
def main():
    if os.geteuid()==0:raise SystemExit("Abre o instalador como utilizador normal.")
    root=tk.Tk();root.title("ORACLE Setup Studio");root.geometry("850x600");root.minsize(760,560)
    bg="#050a07";panel="#12251a";ink="#e4f6e9";pink="#70f5a1";cyan="#a6e2b9";muted="#a6c5af"
    root.configure(bg=bg);style=ttk.Style(root);style.theme_use("clam")
    style.configure("Studio.TButton",background=panel,foreground=ink,padding=12);style.configure("Accent.TButton",background=pink,foreground=bg,padding=14,font=("Sans",12,"bold"))
    style.map("Accent.TButton",background=[("active","#a3ffbd"),("disabled","#263e2d")])
    body=tk.Frame(root,bg=bg,padx=30,pady=24);body.pack(fill="both",expand=True)
    top=tk.Frame(body,bg=bg);top.pack(fill="x")
    try:
        icon=tk.PhotoImage(file=str(Path(__file__).with_name("oracle-icon-128.png"))).subsample(2,2)
        tk.Label(top,image=icon,bg=bg).pack(side="left",padx=(0,12))
    except tk.TclError:icon=None
    title=tk.Frame(top,bg=bg);title.pack(side="left")
    tk.Label(title,text="ORACLE",fg=pink,bg=bg,font=("Sans",28,"bold")).pack(anchor="w")
    tk.Label(title,text="S E T U P  S T U D I O",fg=cyan,bg=bg,font=("Monospace",12,"bold")).pack(anchor="w")
    tk.Label(body,text="Instalação Ubuntu",fg=ink,bg=bg,font=("Sans",19,"bold")).pack(anchor="w",pady=(20,5))
    tk.Label(body,text="Instala as aplicações e prepara este computador para o MATRIX GRID.",bg=bg,fg=muted,wraplength=700,justify="left").pack(anchor="w",pady=(0,12))
    options=tk.Frame(body,bg=panel,padx=18,pady=12);options.pack(fill="x")
    server=tk.BooleanVar(value=False);online=tk.BooleanVar(value=True);connect=tk.BooleanVar(value=True)
    def checkbox(label,v):return tk.Checkbutton(options,text=label,variable=v,bg=panel,fg=ink,activebackground=panel,activeforeground=cyan,selectcolor=bg,font=("Sans",12),anchor="w")
    checkbox("Modo servidor (CLI, sem aplicações gráficas)",server).pack(fill="x")
    checkbox("Instalar dependências e Tailscale (Internet e sudo)",online).pack(fill="x")
    checkbox("Iniciar autenticação Tailscale após instalação",connect).pack(fill="x")
    status=tk.StringVar(value="Pronto. O modo online abre um terminal de autenticação.")
    log=tk.Text(body,bg=panel,fg=ink,wrap="word",height=7,relief="flat",state="disabled");log.pack(fill="both",expand=True,pady=12)
    tk.Label(body,textvariable=status,bg=bg,fg=muted,wraplength=700,justify="left").pack(anchor="w")
    jobs=queue.Queue();running=[False]
    def append(s):
        log.configure(state="normal");log.insert("end",s+"\n");log.see("end");log.configure(state="disabled")
    def start():
        if running[0]:return
        args=["--server"] if server.get() else []
        if not online.get():args+=["--offline"]
        elif not connect.get():args+=["--no-connect"]
        script=str(PAYLOAD/"install-ubuntu.sh")
        cmd=["bash",script,*args]
        if online.get():
            if not messagebox.askokcancel("Instalação online","Será aberto um terminal para sudo, instalação oficial e eventual início de sessão Tailscale. Não serão criadas chaves do MATRIX GRID. Continuar?"):return
            terminal=shutil.which("gnome-terminal") or shutil.which("x-terminal-emulator")
            if not terminal:messagebox.showerror("Terminal indisponível","Usa o instalador CLI incluído na pen.");return
            # Keep terminal open for result/error. Arguments passed separately, not interpolated.
            command=["bash","-c",'bash "$@"; result=$?; echo "Código final: $result"; read -r -p "Enter para fechar " _; exit "$result"',"oracle",script,*args]
            try:
                subprocess.Popen([terminal,* (["--"] if Path(terminal).name=="gnome-terminal" else ["-e"]),*command])
                button.configure(state="disabled")
                status.set("Terminal aberto; confirma o resultado e a autenticação nesse terminal.")
                append("Instalação online iniciada no terminal. Resultado não confirmado nesta janela.")
            except OSError as e:messagebox.showerror("Erro",str(e))
            return
        running[0]=True;button.configure(state="disabled");status.set("A instalar em modo offline…")
        def work():
            try:
                p=subprocess.Popen(cmd,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True,stdin=subprocess.DEVNULL)
                for line in p.stdout or []:jobs.put(("line",line.rstrip()))
                jobs.put(("done",p.wait()))
            except OSError as e:jobs.put(("error",str(e)))
        threading.Thread(target=work,daemon=True).start()
    def poll():
        try:
            while True:
                k,v=jobs.get_nowait()
                if k=="line":append(v)
                else:
                    running[0]=False;button.configure(state="normal")
                    status.set("Instalação concluída." if k=="done" and v==0 else f"Instalação não concluída: {v}")
        except queue.Empty:pass
        root.after(100,poll)
    button=ttk.Button(body,text="Instalar ORACLE + MATRIX GRID",style="Accent.TButton",command=start);button.pack(anchor="e",pady=(12,0))
    def close():
        if running[0]:messagebox.showinfo("Instalação em curso","Aguarda pela conclusão.")
        else:root.destroy()
    root.protocol("WM_DELETE_WINDOW",close)
    if "--self-check" in sys.argv:
        root.update_idletasks();root.update();assert button.winfo_width()>200;root.destroy();print("PASS: setup GUI constructed");return
    root.after(100,poll);root.mainloop()
if __name__=="__main__":main()
