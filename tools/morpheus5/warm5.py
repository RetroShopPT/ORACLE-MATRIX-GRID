from pathlib import Path
import turbo5 as t
if __name__=='__main__' and not Path(__file__).with_name('TURBO_OFF').exists():
    free=t.grid.ram_free_gib() or 0
    models=t.f.http(11440,'/api/ps')['models']
    if (models and free>=10) or (not models and free>=14):
        t.f.http(11440,'/api/chat',dict(model='gemma3:4b',messages=[],stream=False,keep_alive='20m',options=dict(num_gpu=0,num_thread=4,num_ctx=2048)),timeout=110)
