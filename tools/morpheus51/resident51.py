import os,subprocess,sys
from pathlib import Path
root=Path(__file__).resolve().parents[1]
ssd=Path(os.environ['LOCALAPPDATA'])/'Oracle/Morpheus51'
if not (ssd/'manifests/registry.ollama.ai/library/gemma3/4b').is_file():ssd=root/'models/gpt-oss'
os.environ.update(OLLAMA_HOST='127.0.0.1:11440',OLLAMA_MODELS=str(ssd),OLLAMA_NO_CLOUD='1',OLLAMA_NOPRUNE='1',CUDA_VISIBLE_DEVICES='-1',OLLAMA_NUM_PARALLEL='1',OLLAMA_MAX_LOADED_MODELS='1',OLLAMA_KEEP_ALIVE='10m')
sys.exit(subprocess.call([root/'toolchains/ollama-v0.40.23/ollama.exe','serve'],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,creationflags=subprocess.CREATE_NO_WINDOW))
