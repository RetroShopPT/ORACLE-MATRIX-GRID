"""Only fixed public smoke cases use the installed MCP transport."""
import base64
import json
from pathlib import Path
import subprocess
import sys

CASES = {
    "reference": "O que é o MiSTer FPGA?",
    "overflow": "Debug C. Em português, explica em duas frases porque é que o overflow de um inteiro com sinal em C é problemático.",
    "boundary": "Analisa este bug em C: sendo int x = INT_MAX, é garantido que x + 1 dá INT_MIN? Explica em português.",
}


def call_api(prompt, options, context):
    question = CASES[prompt]
    bridge = Path(__file__).resolve().parents[1] / "oracle_mcp_v1.py"
    encoded = base64.b64encode(question.encode()).decode()
    proc = subprocess.run([sys.executable, str(bridge), "oracle_ask", "--prompt-b64", encoded],
                          capture_output=True, timeout=360, check=True)
    envelope = json.loads(proc.stdout)
    if envelope.get("isError"):
        return {"error": "Oracle bridge failed"}
    result = json.loads(envelope["content"][0]["text"])
    if not result.get("complete") or result.get("route") != {"reference":"quick", "overflow":"teacher", "boundary":"c-reference"}[prompt]:
        return {"error": "Incomplete response or route mismatch"}
    return {"output": result["answer"], "metadata": {"route": result["route"]}}
