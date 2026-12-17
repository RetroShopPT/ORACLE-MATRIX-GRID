"""MATRIX GRID Studio: local read-only Linux audit, no enrolment or services."""
import argparse, json, os, platform, shutil, subprocess
from pathlib import Path

def audit():
    mem={}
    try:
        for line in Path('/proc/meminfo').read_text().splitlines():
            key,_,value=line.partition(':')
            if key in ('MemTotal','MemAvailable','SwapTotal','SwapFree'):
                mem[key]=int(value.split()[0])*1024
    except (OSError,ValueError,IndexError): pass
    gpu=None
    if shutil.which('nvidia-smi'):
        try:
            r=subprocess.run(['nvidia-smi','--query-gpu=name,memory.total,driver_version','--format=csv,noheader,nounits'],capture_output=True,text=True,timeout=5,check=True)
            gpu=r.stdout.strip().splitlines()[:8]
        except (OSError,subprocess.SubprocessError): pass
    return {'os':platform.system(),'architecture':platform.machine(),'logical_cpus':os.cpu_count(),
            'memory_bytes':mem,'disk_free_gib':round(shutil.disk_usage(Path.home()).free/1024**3,2),
            'nvidia':gpu,'tools':{x:bool(shutil.which(x)) for x in ('python3','git','gcc','clang','tailscale','nvidia-smi')},
            'enrolled':False,'worker_started':False}
def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--audit',action='store_true');a=p.parse_args()
    if a.audit: print(json.dumps(audit(),indent=2));return
    import tkinter as tk
    root=tk.Tk();root.title('MATRIX GRID Studio — Ubuntu');root.geometry('900x650');root.configure(bg='#14171d')
    tk.Label(root,text='MATRIX GRID  /  STUDIO',bg='#14171d',fg='#ff76ad',font=('Sans',24,'bold')).pack(anchor='w',padx=24,pady=20)
    tk.Label(root,text='Auditoria local • Nó não inscrito • Sem atividade remota',bg='#14171d',fg='#57d7ef',font=('Sans',12)).pack(anchor='w',padx=24)
    text=tk.Text(root,bg='#20252e',fg='#eef2fa',font=('Monospace',12),padx=15,pady=15,relief='flat')
    text.pack(fill='both',expand=True,padx=24,pady=16)
    def refresh():
        text.configure(state='normal');text.delete('1.0','end');text.insert('1.0',json.dumps(audit(),indent=2));text.configure(state='disabled')
    tk.Button(root,text='Atualizar auditoria',bg='#ff76ad',fg='#14171d',command=refresh).pack(anchor='e',padx=24,pady=(0,20))
    refresh();root.mainloop()
if __name__=='__main__':main()
