"""Small opt-in personal profile; no transcripts, model output or cloud storage."""
import json
import os
import re
import sqlite3
import sys
import unicodedata
from pathlib import Path
from contextlib import closing

FIELDS = {"nome": "name", "nickname": "nickname", "nick": "nickname", "alcunha": "nickname"}
LABELS = {"name": "nome", "nickname": "nickname"}
DEFAULT = Path.home() / ("Library/Application Support/ORACLE Chat Studio/private/profile.sqlite3" if sys.platform=="darwin" else ".local/share/oracle-community/private/profile.sqlite3")

def clean(value):
    value = unicodedata.normalize("NFC", value.strip().rstrip(".!?").strip())
    if not 1 <= len(value) <= 64 or not value[0].isalnum():
        raise ValueError("Nome ou nickname inválido.")
    if not all(c.isalnum() or c in " _-.'" for c in value) or len(value.split()) > 6:
        raise ValueError("Nome ou nickname inválido.")
    return value

class Profile:
    def __init__(self, path=DEFAULT):
        self.path = Path(path)
    def connect(self):
        p = self.path
        p.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
        if p.parent.is_symlink() or p.is_symlink():
            raise ValueError("Localização de memória inválida.")
        os.chmod(p.parent, 0o700)
        fd = os.open(p, os.O_CREAT | os.O_RDWR | getattr(os, "O_NOFOLLOW", 0), 0o600)
        os.close(fd)
        os.chmod(p, 0o600)
        c = sqlite3.connect(p, timeout=3)
        c.execute("CREATE TABLE IF NOT EXISTS profile(field TEXT PRIMARY KEY, value TEXT NOT NULL)")
        return c
    def read(self):
        if not self.path.exists():
            return {}
        with closing(self.connect()) as c:
            return {k: v for k,v in c.execute("SELECT field,value FROM profile") if k in LABELS}
    def set(self, field, value):
        if field not in LABELS:
            raise ValueError("Campo desconhecido.")
        value = clean(value)
        with closing(self.connect()) as c, c:
            c.execute("INSERT INTO profile VALUES (?,?) ON CONFLICT(field) DO UPDATE SET value=excluded.value",(field,value))
        return value
    def forget(self, field=None):
        if not self.path.exists():
            return
        with closing(self.connect()) as c, c:
            c.execute("PRAGMA secure_delete=ON")
            if field is None: c.execute("DELETE FROM profile")
            elif field in LABELS: c.execute("DELETE FROM profile WHERE field=?",(field,))
            else: raise ValueError("Campo desconhecido.")

def handle(question, profile):
    """Only explicit user commands write memory. Never parse generated output."""
    q = question.strip().rstrip("?!.")
    m = re.fullmatch(r"memoriza (?:que )?o meu (nome|nickname|nick|alcunha) (?:é |como |= )?(.+)", q, re.I)
    if m:
        field = FIELDS[m.group(1).lower()]
        value = profile.set(field, m.group(2))
        return f"Memória local atualizada: o teu {LABELS[field]} é {value}. Podes pedir para o esquecer."
    m = re.fullmatch(r"esquece o meu (nome|nickname|nick|alcunha)", q, re.I)
    if m:
        profile.forget(FIELDS[m.group(1).lower()])
        return "Informação removida da memória local."
    if q.casefold() == "apaga a minha memória pessoal":
        profile.forget()
        return "Memória pessoal local removida."
    if q.casefold() in ("o que sabes sobre mim", "mostra a minha memória pessoal", "quem sou eu"):
        facts = profile.read()
        return ("Memória pessoal local: " + "; ".join(f"{LABELS[k]}: {v}" for k,v in sorted(facts.items())) + "."
                if facts else "Ainda não guardaste um nome ou nickname na memória local.")
    m = re.fullmatch(r"(?:qual é|lembras-te d[oe]) (?:o )?meu (nome|nickname|nick|alcunha)", q, re.I)
    if m:
        field = FIELDS[m.group(1).lower()]
        value = profile.read().get(field)
        return f"O teu {LABELS[field]} é {value}." if value else f"Ainda não memorizei o teu {LABELS[field]}."
    # A self-identification gets a truthful acknowledgement, not automatic persistence.
    m = re.fullmatch(r"(?:eu sou o|eu sou a|sou o|sou a|chamo-me) (.+?),\s*(?:o (?:meu )?(?:nickname|nick) (?:é que [eé]|[eé])(?: o)?|o meu nickname [eé])\s+(.+)",q,re.I)
    if m:
        try: name,nick=map(clean,m.groups())
        except ValueError: return None
        return (f"Compreendido, {name}. {nick} é o teu nickname, não o teu nome. "
                f"Para guardar entre conversas: «memoriza o meu nome como {name}» e «memoriza o meu nickname como {nick}».")
    return None

def bounded_history(prior):
    if not isinstance(prior,list) or len(prior)%2 or len(prior)>6 or not all(isinstance(s,str) for s in prior):
        return []
    return [{"role":"user" if i%2==0 else "assistant","content":s[-(300 if i%2==0 else 220):]} for i,s in enumerate(prior)]

def model_messages(question, prior):
    return [{"role":"system","content":"És ORACLE, assistente geral privado. Responde em português de Portugal, salvo pedido contrário. Dá prioridade às correções explícitas mais recentes do utilizador. Não inventes factos, nomes, ações ou fontes. Se não souberes, diz que não sabes. Histórico de assistente pode estar errado."}, *bounded_history(prior), {"role":"user","content":question}]
