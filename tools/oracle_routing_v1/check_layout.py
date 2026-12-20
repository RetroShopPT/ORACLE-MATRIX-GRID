import subprocess, tempfile, pathlib, re
edge = pathlib.Path('C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe')
with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as temp:
    root = pathlib.Path(temp)
    html = root / 'preview.html'
    html.write_text(pathlib.Path('preview.html').read_text(encoding='utf-8').replace('<link rel="stylesheet" href="oracle-bbs.css">','<style>'+pathlib.Path('oracle-bbs.css').read_text()+'</style>')+"""<script>
parent.postMessage(JSON.stringify([innerWidth,document.body.scrollWidth,getComputedStyle(document.body).backgroundColor,getComputedStyle(document.querySelector('.prose p')).color]),"*")
</script>""",encoding='utf8')
    for w,h in [(390,844),(1440,900)]:
        outer = root / 'frame.html'
        outer.write_text(f'<iframe width="{w}" height="{h}" src="preview.html"></iframe>'+'<script>onmessage=e=>document.body.dataset.layout=e.data</script>')
        result = subprocess.run([str(edge),'--headless=new','--disable-background-networking','--no-first-run','--user-data-dir='+str(root/'profile'),'--window-size=%s,%s'%(w,h),'--virtual-time-budget=1500','--dump-dom',outer.as_uri()],capture_output=True,timeout=25)
        print(w,re.findall(r'data-layout="([^"]+)"',result.stdout.decode(errors='replace'))[:1],result.returncode)
