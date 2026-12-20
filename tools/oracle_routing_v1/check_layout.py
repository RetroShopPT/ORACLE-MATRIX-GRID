"""Verify the offline fixture with Edge using a disposable profile."""
import json
import html
import pathlib
import re
import subprocess
import tempfile

edge = pathlib.Path('C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe')
with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as temp:
    root = pathlib.Path(temp)
    page = pathlib.Path('preview.html').read_text(encoding='utf-8')
    for css in ['oracle-bbs.css', 'fx.css', 'copper.css']:
        page = page.replace(f'<link rel="stylesheet" href="{css}">',
                            '<style>'+pathlib.Path(css).read_text(encoding='utf-8')+'</style>')
    page = page.replace('<script defer src="oracle-fx.js"></script>', '')
    page += '<script>' + pathlib.Path('oracle-fx.js').read_text(encoding='utf-8') + '</script>'
    page += """<script>
const [fx, crt] = document.querySelectorAll('#oracle-fx button');
const toggle = (button, name) => {
  const before = document.documentElement.hasAttribute(name);
  button.click();
  const changed = document.documentElement.hasAttribute(name) !== before;
  button.click();
  return changed && document.documentElement.hasAttribute(name) === before;
};
const bars = () => [getComputedStyle(document.querySelector('#chat-container'),'::before'),
 getComputedStyle(document.querySelector('nav'),'::after')];
document.documentElement.removeAttribute('data-oracle-fx');
const still = bars().every(s=>s.animationName==='none');
document.documentElement.setAttribute('data-oracle-fx','');
const active = matchMedia('(prefers-reduced-motion: reduce)').matches ? 'none' : 'oracle-copper';
const valid = bars().every((s,i)=>s.pointerEvents==='none' && s.height===(i?'3px':'6px') &&
 s.backgroundImage.includes('linear-gradient') && s.animationName===active);
parent.postMessage(JSON.stringify([innerWidth, document.documentElement.clientWidth, document.documentElement.scrollWidth,
 getComputedStyle(document.body).backgroundColor, getComputedStyle(document.querySelector('.prose p')).color,
 toggle(fx,'data-oracle-fx'),toggle(crt,'data-oracle-crt'),still,valid]),"*");
</script>"""
    (root/'preview.html').write_text('<meta charset="utf-8">'+page,encoding='utf8')
    for w,h in [(320,640),(390,844),(1440,900)]:
        outer = root / 'frame.html'
        outer.write_text('<body><script>onmessage=e=>document.body.dataset.layout=e.data</script>'
                         f'<iframe width="{w}" height="{h}" src="preview.html"></iframe>')
        result = subprocess.run([str(edge),'--headless=new','--disable-background-networking',
            '--no-first-run','--user-data-dir='+str(root/'profile'),'--virtual-time-budget=1500',
            '--dump-dom',outer.as_uri()],capture_output=True,timeout=25,check=True)
        data = re.search(r'data-layout="([^"]+)"',result.stdout.decode(errors='replace'))
        assert data, 'Missing measurement'
        values = json.loads(html.unescape(data[1]))
        print(values)
        assert values[0] == w and values[1] == values[2] and values[3:] == ['rgb(0, 0, 0)','rgb(114, 255, 148)',True,True,True,True]
