"""MATRIX GRID Studio: local read-only Linux audit, no enrolment or services."""
import argparse,json,os,platform,shutil,subprocess
from pathlib import Path
GIB=1024**3
def audit():
    mem={}
    try:
        for line in Path('/proc/meminfo').read_text().splitlines():
            key,_,value=line.partition(':')
            if key in ('MemTotal','MemAvailable','SwapTotal','SwapFree'):mem[key]=int(value.split()[0])*1024
    except (OSError,ValueError,IndexError):pass
    gpu=None
    def probe(args):
        try:return subprocess.run(args,capture_output=True,text=True,timeout=5,check=True).stdout.strip()
        except (OSError,subprocess.SubprocessError):return None
    if shutil.which('nvidia-smi'):
        value=probe(['nvidia-smi','--query-gpu=name,memory.total,driver_version','--format=csv,noheader,nounits'])
        if value:gpu=value.splitlines()[:8]
    ts=bool(shutil.which('tailscale'));ip=probe(['tailscale','ip','-4']) if ts else None
    free=round(shutil.disk_usage(Path.home()).free/GIB,2)
    return {'os':platform.system(),'architecture':platform.machine(),'logical_cpus':os.cpu_count(),
            'memory_bytes':mem,'disk_free_gib':free,'reserve_ok':free>=25,'nvidia':gpu,
            'tools':{x:bool(shutil.which(x)) for x in ('python3','git','gcc','clang','tailscale','nvidia-smi','llama-cli')},
            'tailscale_address_available':bool(ip),'enrolled':False,'worker_started':False}
def gui(self_check=False):
    import tkinter as tk
    from tkinter import ttk,filedialog,messagebox
    import threading,queue
    root=tk.Tk();root.title('MATRIX GRID Studio — Ubuntu');root.geometry('1040x690');root.minsize(860,610)
    bg='#14171d';rail='#20252e';panel='#292f3b';ink='#eef2fa';muted='#a3afbf';pink='#ff76ad';cyan='#57d7ef'
    root.configure(bg=bg);root.columnconfigure(1,weight=1);root.rowconfigure(0,weight=1)
    style=ttk.Style(root);style.theme_use('clam');style.configure('Studio.TButton',background=panel,foreground=ink,padding=10,bordercolor='#455369')
    style.map('Studio.TButton',background=[('active','#404c60')])
    sidebar=tk.Frame(root,bg=rail,width=240);sidebar.grid(row=0,column=0,sticky='nsew');sidebar.grid_propagate(False)
    try:
        icon=tk.PhotoImage(file=str(Path(__file__).with_name('assets')/'oracle-icon-128.png')).subsample(2,2)
        tk.Label(sidebar,image=icon,bg=rail).pack(anchor='w',padx=20,pady=(24,4))
    except tk.TclError:icon=None
    tk.Label(sidebar,text='MATRIX GRID',font=('Sans',20,'bold'),bg=rail,fg=pink).pack(anchor='w',padx=20)
    tk.Label(sidebar,text='S T U D I O',font=('Monospace',12),bg=rail,fg=cyan).pack(anchor='w',padx=20,pady=(0,22))
    current={};jobs=queue.Queue();status=tk.StringVar(value='A verificar o computador…')
    tk.Label(sidebar,text='Nó Linux',bg=rail,fg=ink,font=('Sans',14,'bold')).pack(anchor='w',padx=20)
    tk.Label(sidebar,text='MATRIX GRID: não inscrito',bg=rail,fg=muted,wraplength=190,justify='left').pack(anchor='w',padx=20,pady=(8,12))
    body=tk.Frame(root,bg=bg);body.grid(row=0,column=1,sticky='nsew',padx=24,pady=20);body.columnconfigure(0,weight=1);body.rowconfigure(4,weight=1)
    tk.Label(body,text='Visão geral do sistema',bg=bg,fg=ink,font=('Sans',26,'bold')).grid(row=0,column=0,sticky='w')
    tk.Label(body,text='Auditoria local • Sem envio de dados • Sem execução remota',bg=bg,fg=cyan,font=('Sans',11)).grid(row=1,column=0,sticky='w',pady=(4,16))
    cards=tk.Frame(body,bg=bg);cards.grid(row=2,column=0,sticky='ew',pady=(0,12));vars=[]
    for i,name in enumerate(('CPU','RAM DISPONÍVEL','DISCO LIVRE','TAILSCALE')):
        cards.columnconfigure(i,weight=1);box=tk.Frame(cards,bg=panel,padx=12,pady=14);box.grid(row=0,column=i,sticky='nsew',padx=(0,7))
        tk.Label(box,text=name,bg=panel,fg=muted,font=('Sans',9,'bold')).pack(anchor='w')
        v=tk.StringVar(value='—');vars.append(v);tk.Label(box,textvariable=v,bg=panel,fg=cyan,font=('Sans',15,'bold')).pack(anchor='w',pady=(6,0))
    tk.Label(body,text='Hardware e ferramentas',bg=bg,fg=ink,font=('Sans',15,'bold')).grid(row=3,column=0,sticky='w',pady=(7,8))
    wrap=tk.Frame(body,bg=panel);wrap.grid(row=4,column=0,sticky='nsew');wrap.rowconfigure(0,weight=1);wrap.columnconfigure(0,weight=1)
    detail=tk.Text(wrap,bg=panel,fg=ink,font=('Monospace',11),padx=12,pady=12,relief='flat',wrap='word',state='disabled');detail.grid(row=0,column=0,sticky='nsew')
    scroll=ttk.Scrollbar(wrap,command=detail.yview);scroll.grid(row=0,column=1,sticky='ns');detail.configure(yscrollcommand=scroll.set)
    tk.Label(body,textvariable=status,bg=bg,fg=muted,wraplength=650,justify='left').grid(row=5,column=0,sticky='w',pady=12)
    def refresh():
        refresh_button.configure(state='disabled');status.set('A atualizar auditoria…')
        def run():
            try:jobs.put(audit())
            except Exception as e:jobs.put(e)
        threading.Thread(target=run,daemon=True).start()
    def poll():
        try:
            a=jobs.get_nowait();refresh_button.configure(state='normal')
            if isinstance(a,Exception):status.set('Auditoria indisponível: '+str(a)[:160])
            else:
                current.clear();current.update(a);m=a['memory_bytes'].get('MemAvailable')
                for v,s in zip(vars,(str(a['logical_cpus'] or '—'),f'{m/GIB:.1f} GiB' if m else '—',f"{a['disk_free_gib']:.1f} GiB",'Ligado' if a['tailscale_address_available'] else 'Pendente')):v.set(s)
                lines=[f"Arquitetura: {a['architecture']}","GPU NVIDIA: "+('; '.join(a['nvidia']) if a['nvidia'] else 'não detetada / indisponível'),"Reserva de disco: "+('OK' if a['reserve_ok'] else 'ABAIXO DE 25 GiB'),"", "Ferramentas:"]
                lines += [f"  {n:<16} {'Disponível' if x else 'Não detetada'}" for n,x in a['tools'].items()]
                detail.configure(state='normal');detail.delete('1.0','end');detail.insert('1.0','\n'.join(lines));detail.configure(state='disabled')
                status.set('Auditoria concluída. Inscrição e execução MATRIX GRID requerem autorização e CA/chave individual.')
        except queue.Empty:pass
        root.after(100,poll)
    def export():
        if not current:messagebox.showinfo('Auditoria','Atualiza primeiro a auditoria.');return
        path=filedialog.asksaveasfilename(defaultextension='.json',initialfile='matrix-grid-linux-audit.json',filetypes=[('JSON','*.json')])
        if path:
            try:Path(path).write_text(json.dumps(current,indent=2)+'\n');status.set('Relatório guardado localmente.')
            except OSError as e:messagebox.showerror('Erro',str(e))
    refresh_button=ttk.Button(sidebar,text='Atualizar auditoria',style='Studio.TButton',command=refresh);refresh_button.pack(fill='x',padx=16,pady=6)
    ttk.Button(sidebar,text='Guardar relatório',style='Studio.TButton',command=export).pack(fill='x',padx=16,pady=6)
    tk.Label(sidebar,text='COMMUNITY EDITION',bg=rail,fg=cyan,font=('Monospace',10)).pack(side='bottom',anchor='w',padx=20,pady=22)
    if self_check:
        root.update_idletasks();root.update();assert detail.winfo_width()>300;root.destroy();return
    refresh();root.after(100,poll);root.mainloop()
def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--audit',action='store_true');p.add_argument('--self-check',action='store_true');a=p.parse_args()
    if a.audit:print(json.dumps(audit(),indent=2))
    else:
        gui(a.self_check)
        if a.self_check:print("PASS: MATRIX GRID GUI constructed")
if __name__=='__main__':main()
