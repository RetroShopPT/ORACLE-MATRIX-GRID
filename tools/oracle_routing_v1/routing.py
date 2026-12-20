"""Local RouteLLM role selection for ORACLE FUSION. No model or network I/O."""
import re
from .core import Router, ModelPair


class OracleRouter(Router):
    """Engineering heuristic, not a calibrated win probability."""
    def calculate_strong_win_rate(self, prompt):
        hard = re.search(
            r"\b(debug|bug|race condition|deadlock|overflow|underflow|optimi[sz]\w*|"
            r"otimi[sz]\w*|prove|prova|invariante?s?|invariants?|demonstra|"
            r"regress\w+|memory leak|fuga de memória|undefined behavior)\b",
            prompt, re.I)
        return 0.9 if hard else (0.7 if len(prompt) >= 900 else 0.2)


def select(question, baseline):
    if baseline not in ("general", "knowledge", "analysis", "coding"):
        return baseline
    if re.search(r"\b(traduz|tradução|translate|rewrite|reformula|resume|resumo|summari[sz]e)\b",
                 question, re.I):
        return baseline
    pair = ModelPair("software" if baseline == "coding" else "reasoning", baseline)
    return OracleRouter().route(question, 0.65, pair)
