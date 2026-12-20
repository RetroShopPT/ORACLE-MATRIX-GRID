"""Oracle 1.3. Windows first, optional guarded specialist, no cloud."""
import queue,threading,uuid
import re,sys,time,platform
from pathlib import Path
from urllib.error import HTTPError
from .teacher import assess,ask_local
BASE=Path(__file__).resolve().parents[2]/'research-v4'
MODEL='gemma3:4b'
CPU='http://127.0.0.1:11440'
TOPICS=re.compile(r'(?i)\b(neo68k|m68k|68000|arm64|aarch64|verilog|fpga|neon|blitter|agnus|ccr)\b')

def exact(q):
    s=' '.join(q.lower().split())
    # Reuse reviewed definitions only for complete, standalone matches.
    m=re.fullmatch(r'(?:(?:explica|diz)(?: numa frase)?[ :]+)?(?:o que é|para que serve) (?:a |uma |um |o )?(?:memória )?(ram|rom|fpga|ccr|cpu|gpu)[?.!]*',s)
    if m:
        definitions={
            'ram':'A RAM guarda temporariamente dados e instruções em uso para que o processador lhes aceda rapidamente.',
            'rom':'A ROM é memória não volátil destinada sobretudo à leitura, usada por exemplo para guardar firmware.',
            'fpga':'Uma FPGA é um circuito integrado cuja lógica e interligações se podem configurar para implementar circuitos digitais.',
            'ccr':'Na família M68K, o CCR reúne os indicadores X, N, Z, V e C usados nas operações e nos testes condicionais.',
            'cpu':'A CPU executa as instruções dos programas e coordena as operações do computador.',
            'gpu':'A GPU executa muitas operações em paralelo, por exemplo para desenhar gráficos ou calcular operações de redes neuronais.'}
        return dict(answer=definitions[m[1]],route='local-definition',node=platform.node(),status='reviewed_reference',complete=True,generation_performed=False,version='1.3.0')
    flag=re.fullmatch(r'(?:(?:explica|descreve)(?: numa frase)?[ :]+)?(?:(?:o que (?:faz|é|indica|significa)|para que serve) )?(?:a |o )?(?:flag|bit) ([xnzvc])(?: do ccr)? (?:no|do|da família) (?:m68k|neo68k|68000|m68000)[?.!]*',s)
    if flag:
        f=flag[1].upper()
        meanings={
          'X':'é o bit de extensão usado, por exemplo, para propagar o transporte entre parcelas numa soma multiprecisão com ADDX.',
          'N':'assinala normalmente um resultado negativo segundo o bit de sinal da largura da operação.',
          'Z':'indica normalmente resultado zero. O overflow com sinal é indicado por V. Em ADDX, um resultado não nulo limpa Z e um resultado zero conserva o valor anterior de Z.',
          'V':'assinala overflow aritmético com sinal nas instruções que o calculam.',
          'C':'indica transporte numa adição ou empréstimo numa subtração sem sinal, consoante a instrução.'}
        return dict(answer='No M68K, a flag '+f+' '+meanings[f],source='https://www.nxp.com/docs/en/reference-manual/M68000PRM.pdf',route='ccr-reference',node=platform.node(),status='reviewed_reference',complete=True,generation_performed=False,version='1.3.0')
    if not re.fullmatch(r'(?:(?:responde numa frase|em uma frase)[: ,]+)?quant[ao]s (?:opcodes|combinações|valores|padrões)(?: binários| distintas?| distintos?)?(?: existem| são possíveis)?(?: (?:numa palavra|num campo|num opcode|de opcode))* de (?:8|16|32) bits(?: existem| são possíveis)?(?: (?:no|do) (?:m68k|neo68k|68000))?(?:,? incluindo (?:os )?(?:ilegais|inválidos))?[?.!]*',s):
        return None
    if 'opcode' in s and 'incluindo' not in s:return None
    n=int(re.search(r'(\d+) bits',s)[1])
    return dict(answer=f'2^{n} = {1<<n} padrões de bits possíveis. A contagem inclui todas as codificações e não determina quantas instruções são legais.',route='bit-count',node=platform.node(),status='computed',complete=True,generation_performed=False,semantic_quality_verified=True,version="1.3.0")

LABELS=('M68K','NEO68K','68000','ARM64','AARCH64','VERILOG','FPGA','NEON','BLITTER','AGNUS','CCR')
def peer(http,url,topics,native=False):
    try:
        job=uuid.uuid4().hex
        body=dict(job=job,protocol=13,kind='native' if native else 'review',part=0 if native else LABELS.index(topics[0]))
        r=http(url+'/v1/grid13',body,timeout=14)
        if r.get('job')!=job or r.get('protocol')!=13:return dict(status='invalid')
        if r.get('state')=='windows_preferred':return dict(status='windows_preferred')
        if native and r.get('state')=='native_report':return dict(status='native_report',timestamp=r['timestamp'],comparisons=r['comparisons'])
        if r.get('state')=='suggestion' and isinstance(r.get('checks'),str):
            return dict(status='suggestion',checks=r['checks'][:650],verified=False)
        return dict(status='deferred' if r.get('state') in ('resource_deferred','mobile_deferred') else 'unavailable')
    except (OSError,ValueError,TypeError,KeyError,AttributeError):return dict(status='unavailable')

def cpu(http,q,budget):
    n=min(budget,256)
    body=dict(model=MODEL,stream=False,keep_alive='20m',options=dict(num_gpu=0,num_thread=4,num_ctx=2048,num_predict=n,temperature=0.1),
        messages=[dict(role='system',content="Answer concisely in the user's language. Use European Portuguese for Portuguese. Never invent facts or sources."),dict(role='user',content=q)])
    row=http(CPU+'/api/chat',body,timeout=80)
    if row.get('model')!=MODEL or not row.get('done'):raise ValueError('incomplete')
    return assess(dict(choices=[dict(message=row['message'],finish_reason=row.get('done_reason'))],model=MODEL),n)

def deferred(reason):
    return dict(status='deferred',reason=reason,answer='',complete=False,semantic_quality_verified=False,automatic_retry=False)

def dispatch(http,endpoint,q,budget,route,ready,mac,eligible,review):
    topics=list(dict.fromkeys(t.upper() for t in TOPICS.findall(q)))[:3]
    fast=eligible and ready()
    pool=None
    start=time.monotonic()
    if topics and fast and mac:
        pool=queue.Queue(1)
        threading.Thread(target=lambda:pool.put(peer(http,mac,topics,bool(re.search(r'(?i)apple silicon|macos|mac nativo|m1 mac',q)))),daemon=True).start()
    try:
        if fast:
            result=cpu(http,q,budget)
            route='windows-turbo'
        else:result=ask_local(http,endpoint,q,budget)
    except HTTPError as e:
        if e.code!=503:raise
        result=deferred('fusion_503')
        if fast:
            try:
                result=ask_local(http,endpoint,q,budget)
                route='windows-fusion-fallback'
            except (OSError,ValueError,KeyError):result=deferred('fusion_unavailable')
        elif eligible and ready():
            try:
                result=cpu(http,q,budget)
                route='windows-turbo-fallback'
            except (OSError,ValueError,KeyError):result=deferred('cpu_unavailable')
    except (OSError,ValueError,KeyError):
        result=deferred('backend_unconfirmed')
    if result.get('answer') and (review(result['answer']) or
        ('ccr' in q.lower() and re.search(r'(?i)\bZ\b[^.\n]{0,60}\boverflow\b',result['answer']) and not re.search(r'\bV\b',result['answer']))):
        result=deferred('quality_review')
    result.update(node=platform.node(),route=route,version='1.3.0')
    if pool:
        try:result['peer']=pool.get_nowait()
        except queue.Empty:result['peer']=dict(status='deadline')
    result['seconds']=round(time.monotonic()-start,3)
    return result


def run(http,endpoint,q,budget,route):
    if endpoint!='http://127.0.0.1:8767':raise ValueError('invalid endpoint')
    sys.path.insert(0,str(BASE))
    import turbo5,oracle_auto_gateway as gw
    topics=TOPICS.search(q)
    eligible=(len(q)<=650 and (route=='quick' or bool(topics)) and not gw.web_intent(q)
              and not gw.is_c(q) and not gw.is_mister(q) and not gw.definition(q)
              and not re.search(r'(?i)https?://|github|commit|reposit|projeto|ficheiro|documento|anexo|encomenda|agora|versão|latest|/project|oracle|olie|matrix grid|minha |meu |código completo|escreve código',q)
              and gw.local_answer(q,[dict(role='user',content=q)]) is None)
    if (BASE/'TURBO_OFF').exists():eligible=False
    mac=None if (BASE/'PEER_OFF').exists() or (BASE.parent/'deploy/matrix-grid-m2/GRID13_OFF').exists() else gw.MAC
    return dispatch(http,endpoint,q,budget,route,turbo5.ready,mac,eligible,lambda s:gw.repetitive(s) or gw.repeated_bullets(s))
