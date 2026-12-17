"""Portable Ubuntu retrieval backend; no Apple runtime or external provider calls."""
import re
import shutil
import subprocess
from pathlib import Path
from types import SimpleNamespace

GIB = 1024**3

class LinuxBackend:
    supports_generation = False
    def __init__(self, root):
        self.root = Path(root).resolve()
        self.docs = []
        self.olie = SimpleNamespace(guardian=self.guardian)
    def guardian(self, heavy=True):
        return {"allowed": False, "reasons": ["MLX indisponível em Linux; backend de geração por validar."],
                "host": {"free_gib": shutil.disk_usage(self.root).free/GIB}}
    def models(self):
        return []
    def projects(self):
        return ["ORACLE"] if self.docs else []
    def setup_index(self):
        if shutil.disk_usage(self.root).free < 25*GIB:
            raise ValueError("Reserva mínima de 25 GiB.")
        # Read only public committed Markdown blobs, never arbitrary user paths.
        def git(*args):
            return subprocess.check_output(["git","-C",str(self.root),*args],timeout=10)
        commit=git("rev-parse","HEAD").decode().strip()
        paths=git("ls-tree","-r","--name-only","-z",commit).decode().split("\0")
        docs=[]
        for path in sorted(p for p in paths if p.lower().endswith(".md"))[:100]:
            if int(git("cat-file","-s",f"{commit}:{path}"))>256*1024: continue
            content=git("show",f"{commit}:{path}").decode("utf-8",errors="replace")
            words=content.split()
            for i in range(0,min(len(words),4000),75):
                excerpt=" ".join(words[i:i+75])
                docs.append((path,commit,excerpt))
        self.docs=docs
        return f"Índice lexical em memória: {len(docs)} excertos de documentação versionada. Nenhum modelo descarregado."
    def ask(self, mode, choice, question, prior=None):
        if mode!="Pesquisa RAG" or choice!="ORACLE" or not self.docs: raise ValueError("Prepara o índice RAG primeiro.")
        if not 1<=len(question.strip())<=350: raise ValueError("Pesquisa: máximo 350 caracteres.")
        terms=set(re.findall(r"\w+",question.casefold()))
        ranked=[]
        for path,commit,excerpt in self.docs:
            score=len(terms & set(re.findall(r"\w+",excerpt.casefold())))
            if score: ranked.append((score,path,commit,excerpt))
        lines=["Pesquisa lexical local — excertos, não resposta gerada."]
        for _,path,commit,excerpt in sorted(ranked,reverse=True)[:3]:
            lines.append(f"{path} | {commit[:12]}\n{excerpt}")
        if len(lines)==1:lines.append("Não encontrei evidência no índice.")
        return "\n\n".join(lines)
