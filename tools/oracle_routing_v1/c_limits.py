"""Reviewed ISO C reference for simple signed int boundary questions."""
import re

SOURCE = "https://www.open-std.org/jtc1/sc22/wg14/www/docs/n1570.pdf"
DECL = re.compile(r"\bint\s+([a-zA-Z_]\w*)\s*=\s*(INT_MAX|INT_MIN)\b(?=\s*[,;?]|$)")
EXCLUDE = re.compile(
    r"unsigned|atomic|volatile|long|short|char|wrapv|ftrapv|C\+\+|C#|"
    r"\b(code|código|codigo|example\w*|exemplo\w*|implement\w*|função|function|"
    r"traduz\w*|translate|escreve|write|corrig\w*|fix|json|tabela|table|"
    r"assembly|asm|cast|macro|C23|compiler|compilador|python|rust|inglês)\b|"
    r"[{}#~&|*/%<>]|(?:\d+[uUlL])", re.I)


def explain_limit(question):
    if (len(question) > 250 or question.count("?") != 1
            or not re.search(r"\b(?:[Ee]m|[Ii]n)\s+C(?:11|17|99)?\b", question)
            or EXCLUDE.search(question)):
        return None
    pt = bool(re.search(r"\b[Ee]m C", question))
    if not re.search(r"\b(garantid[oa]|guaranteed|definid[oa]|defined|overflow)\b", question, re.I):
        return None
    decls = list(DECL.finditer(question))
    if len(decls) > 1:
        return None
    expr = question
    if decls:
        decl = decls[0]
        expr = question[decl.end():]
        expr = re.sub(r"\b" + re.escape(decl[1]) + r"\b", decl[2], expr)
    # Only ordinary int arithmetic with one small positive int literal.
    match = re.search(r"\b(INT_MAX|INT_MIN)\s*([+-])\s*([1-9][0-9]{0,4})\b(?!\.\d)", expr)
    if (not match or int(match[3]) > 32767 or len(re.findall(r"[+-]", question)) != 1
            or (match[1], match[2]) not in (("INT_MAX","+"),("INT_MIN","-"))):
        return None
    if re.search(r"\)\s*$", expr[:match.start()]) or re.search(r"\b(?:int|signed)\s*\)", question):
        return None
    formula = " ".join(match.groups())
    if pt:
        answer = (f"Em C, {formula} tem comportamento indefinido. O resultado matemático "
                  "fica fora do intervalo de int com sinal. A linguagem não garante que "
                  "o valor passe para o extremo oposto.")
    else:
        answer = (f"In C, {formula} has undefined behavior. The mathematical result is "
                  "outside the signed int range. The language does not guarantee wraparound.")
    return answer + "\n\nISO C11 · WG14 N1570 §6.5 ¶5 · " + SOURCE
