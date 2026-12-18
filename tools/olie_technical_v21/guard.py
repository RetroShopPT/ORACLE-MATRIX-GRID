"""Bounded local NF4 QLoRA, no production promotion and no generated-code execution."""
import argparse,contextlib,datetime as dt,json,math,os,pathlib,platform,shutil,subprocess,sys,time
REV="83c0546c452cd88e9908dcfa0968418d5e3da467"
def gpu():
    line=subprocess.check_output(["nvidia-smi","--query-gpu=temperature.gpu,memory.free,utilization.gpu","--format=csv,noheader,nounits"],text=True,timeout=8).splitlines()[0]
    return tuple(map(int,line.split(",")))
def gate(root,start,initial=False):
    if time.monotonic()-start>420:raise RuntimeError("deadline")
    if shutil.disk_usage(root).free<40*1024**3:raise RuntimeError("disk reserve")
    t,free,util=gpu()
    if t>=75 or free<(3500 if initial else 600) or (initial and util>25):raise RuntimeError("GPU gate")
@contextlib.contextmanager
def lock(path):
    if not path.is_file() or path.is_symlink():raise RuntimeError("shared XLD lock required")
    with path.open("r+b") as f:
        if os.name=="nt":
            import msvcrt
            msvcrt.locking(f.fileno(),msvcrt.LK_NBLCK,1)
        else:
            import fcntl
            fcntl.flock(f,fcntl.LOCK_EX|fcntl.LOCK_NB)
        try:yield
        finally:
            f.seek(0)
            if os.name=="nt":msvcrt.locking(f.fileno(),msvcrt.LK_UNLCK,1)
            else:fcntl.flock(f,fcntl.LOCK_UN)
