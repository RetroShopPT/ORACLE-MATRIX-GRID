"""MATRIX GRID Windows Studio — explicit, bounded local audit and one-shot worker."""
import ipaddress
import json
from pathlib import Path
import threading
import tkinter as tk
from tkinter import ttk, filedialog, messagebox
import windows_audit
import grid_agent

NODES=("windows-01","windows-02")
def worker_params(node,server,ca,key,work,compiler=""):
    if node not in NODES:raise ValueError("Seleciona o nó autorizado.")
    ip=ipaddress.IPv4Address(server.strip())
    if ip not in ipaddress.IPv4Network("100.64.0.0/10"):raise ValueError("Usa o IPv4 Tailscale autorizado.")
    def file(value):
        p=Path(value)
        if not p.is_absolute() or not p.is_file() or p.is_symlink():raise ValueError("Seleciona um ficheiro local válido.")
        return p
    scratch=Path(work)
    if not scratch.is_absolute() or not scratch.is_dir() or scratch.is_symlink():raise ValueError("Seleciona uma pasta de trabalho existente.")
    return str(ip),9443,file(ca),file(key),node,scratch,file(compiler) if compiler else None

class Studio:
    def __init__(self,root):
        self.root=root;root.title("MATRIX GRID · Windows Studio");root.geometry("760x610");root.minsize(680,560)
        style=ttk.Style(root);style.theme_use("clam");style.configure("TFrame",background="#0b160f");style.configure("TLabel",background="#0b160f",foreground="#e4f6e9",font=("Segoe UI",10));style.configure("Title.TLabel",font=("Segoe UI",21,"bold"),foreground="#70f5a1");style.configure("TButton",padding=7,background="#12251a",foreground="#e4f6e9",bordercolor="#315841");style.map("TButton",background=[("active","#234331")])
        frame=ttk.Frame(root,padding=20);frame.pack(fill="both",expand=True)
        ttk.Label(frame,text="MATRIX GRID",style="Title.TLabel").pack(anchor="w")
        ttk.Label(frame,text="Windows Studio · Auditoria local e agente de testes").pack(anchor="w",pady=(0,12))
        self.node=tk.StringVar(value=NODES[0]);ttk.Combobox(frame,values=NODES,textvariable=self.node,state="readonly").pack(anchor="w")
        tabs=ttk.Notebook(frame);tabs.pack(fill="both",expand=True,pady=12)
        audit=ttk.Frame(tabs,padding=16);worker=ttk.Frame(tabs,padding=16);tabs.add(audit,text="Auditoria");tabs.add(worker,text="Agente")
        ttk.Label(audit,text="Inventário local de CPU, RAM, armazenamento, NVIDIA e ferramentas.\nNão envia dados nem altera configurações.",wraplength=550).pack(anchor="w",pady=(0,10))
        self.audit_button=ttk.Button(audit,text="Guardar relatório JSON…",command=self.audit);self.audit_button.pack(anchor="w")
        self.vars={k:tk.StringVar() for k in ("server","ca","key","work","compiler")}
        labels=(("server","IPv4 Tailscale do Mac"),("ca","Certificado CA público"),("key","Ficheiro de chave do nó (privado)"),("work","Pasta de trabalho local"),("compiler","Compilador C (opcional)"))
        for i,(k,label) in enumerate(labels):
            ttk.Label(worker,text=label).grid(row=i,column=0,sticky="w",pady=6)
            ttk.Entry(worker,textvariable=self.vars[k],width=32).grid(row=i,column=1,sticky="ew",pady=6)
            if k!="server":ttk.Button(worker,text="Escolher…",command=lambda k=k:self.select(k)).grid(row=i,column=2,padx=5)
        worker.columnconfigure(1,weight=1)
        ttk.Label(worker,text="Apenas um trabalho sintético autorizado por execução.\nO servidor e ACL Tailscale devem estar previamente preparados.",wraplength=550).grid(row=5,column=0,columnspan=3,sticky="w",pady=7)
        self.worker_button=ttk.Button(worker,text="Executar um trabalho",command=self.worker);self.worker_button.grid(row=6,column=0,columnspan=3,sticky="w")
        self.status=tk.StringVar(value="Pronto. Nenhum trabalho ou ligação iniciado.")
        ttk.Label(frame,textvariable=self.status,wraplength=680).pack(anchor="w")
        self.busy=False;root.protocol("WM_DELETE_WINDOW",self.close)
    def close(self):
        if self.busy:messagebox.showinfo("Operação em curso","Aguarda a conclusão da operação.")
        else:self.root.destroy()
    def select(self,k):
        value=filedialog.askdirectory() if k=="work" else filedialog.askopenfilename()
        if value:self.vars[k].set(value)
    def run(self,fn,success):
        if self.busy:return
        self.busy=True
        for button in (self.audit_button,self.worker_button):button.state(["disabled"])
        self.status.set("A executar…")
        def task():
            try: result=fn(); message=success(result)
            except Exception as e:message="Operação não concluída: "+type(e).__name__+". Verifica a configuração local."
            self.root.after(0,lambda:self.finish(message))
        threading.Thread(target=task,daemon=True).start()
    def finish(self,message):
        self.busy=False;self.status.set(message)
        for button in (self.audit_button,self.worker_button):button.state(["!disabled"])
    def audit(self):
        node=self.node.get()
        out=filedialog.asksaveasfilename(defaultextension=".json",initialfile="matrix-grid-"+node+".json",filetypes=[("JSON","*.json")])
        if not out:return
        path=Path(out)
        if path.suffix.lower()!=".json" or path.exists():messagebox.showerror("Ficheiro","Escolhe um novo ficheiro JSON; não será substituído.");return
        def perform():
            report=windows_audit.inventory(node)
            with path.open("x",encoding="utf-8") as f:json.dump(report,f,indent=2,ensure_ascii=False);f.write("\n")
            return path.name
        self.run(perform,lambda x:"Auditoria guardada: "+x+". Envia apenas o relatório JSON.")
    def worker(self):
        try:args=worker_params(self.node.get(),**{k:v.get() for k,v in self.vars.items()})
        except (ValueError,OSError) as e:messagebox.showerror("Configuração",str(e));return
        if not messagebox.askyesno("Autorização","Confirmas a ligação a este Mac autorizado e a execução de no máximo um trabalho sintético?"):return
        def perform():
            server,port,ca,key,node,work,compiler=args
            return grid_agent.worker_once(server,port,ca,grid_agent.read_key(key),node,work,compiler)
        self.run(perform,lambda r:"Resultado: "+str(r.get("status", "resposta recebida"))[:80])
def main():
    root=tk.Tk();Studio(root);root.mainloop()
if __name__=="__main__":main()
