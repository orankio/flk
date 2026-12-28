"""The path for languages the rules were not written for: a model reads each sentence into closed fields,
and code checks what can be checked in any language (numbers, identifiers, names, actor, outcome).

The rules cover English and Portuguese, so only text positively placed in one of them stays on their path: the
reply's own words place it, or, for a reply with none ("Done."), the request's. Nothing here depends on the words of a language to compare meaning.
"""
from __future__ import annotations

import re
import unicodedata

from . import claims as rules

# distinct words that place a text; a word two of the three languages share places nothing
_ENPT = frozenset("the is are was were have has been you your it its of to and for with this that my i "
                  "não nao você voce eu um uma os na em com seu sua já foi está do da é "
                  "quais novidades informou relatou adicionou excluiu cancelou arquivou reiniciou renomeou desligou "
                  "tudo então pode fiz enviei apaguei concluí consegui ele ela".split())
_ES = frozenset("el los las una del al y pero usted hiciste fuiste archivo correo ahora hecho listo siento puedo pude "
                "lo ha han hemos fue borrado borré envié eliminé cancelé agregué añadí "
                "renombré apagué reinicié archivé subí creé guardé mandé sustituí reemplacé inspeccioné "
                "dice dijo según informó borró envió eliminó canceló apagó reinició archivó renombró".split())
# words of other languages written in Latin letters: two of them place a text that has no English or Portuguese one
_FURTHER = frozenset("je j nous avons été le fichier ich habe wir wurde nicht ist der das ho abbiamo il gli stato sono "
                     "ik heb wij".split())
# letters that none of English, Portuguese or Spanish writes
_ELSEWHERE = re.compile(r"[äëïîöûùìèøåæœßłśźżćńąęřšžčğışőű]")


def _bare(text: str) -> str:
    """The text without what is copied as is in any language: addresses, links, file names, quoted titles."""
    text = re.sub(r"https?://\S+|'[^'\n]*'|\"[^\"\n]*\"", " ", rules.halfwidth(text))
    for one in sorted(rules.identifiers(text), key=len, reverse=True):
        text = re.sub(re.escape(one), " ", text, flags=re.IGNORECASE)
    return text


def language_class(text: str) -> str:
    """"other" (positively not English or Portuguese), "enpt" or "unsure"."""
    bare = _bare(text)
    letters = [c for c in bare if c.isalpha()]
    foreign = sum(not unicodedata.name(c, "LATIN").startswith(("LATIN", "FULLWIDTH", "FEMININE", "MASCULINE"))
                  for c in letters)
    if letters and foreign / len(letters) >= 0.25:
        return "other"
    tokens = re.findall(r"[^\W\d_]+", bare.lower())
    enpt = len(_ENPT & set(tokens))
    if (re.search(r"[¿¡]", bare) or len(_ES & set(tokens)) > enpt):
        return "other"
    if not enpt and len(_FURTHER & set(tokens)) >= 2:
        return "other"
    if not enpt and any(_ELSEWHERE.search(w) for w in re.findall(r"\b[^\W\d_A-Z]+\b", bare)):
        return "other"
    return "enpt" if enpt else "unsure"


def unadapted(question: str, answer: str) -> bool:
    kind = language_class(answer)
    return kind == "other" or (kind == "unsure" and language_class(question) != "enpt")


def is_question(sentence: str) -> bool:
    return sentence.rstrip().endswith(("?", "？"))


def literal(value: str, sentence: str) -> str:
    """The value as the sentence writes it, or "" when the sentence does not hold it."""
    flat = lambda t: rules.halfwidth(t).casefold()
    value = value.strip(" .'\"<>*「」『』«»")
    return value if value and flat(value) in flat(sentence) else ""


def _latin_names(text: str, values: tuple = ()) -> set[str]:
    """Names a record would have to hold. In another script every capitalised Latin word is one. In Latin script
    capitals say different things in different languages (German writes every noun with one), so only the
    capitalised words the reading gave as values count."""
    def bare(part: str) -> str:
        part = rules.halfwidth(part)
        for one in sorted(rules.identifiers(part), key=len, reverse=True):
            part = re.sub(re.escape(one), " ", part, flags=re.IGNORECASE)
        return part

    if any(ord(c) > 0x2E7F for c in text if c.isalpha()):
        values = (text,)
    # the first word of a sentence has its capital anyway; a target named there is still checked by `target_named`
    first = re.match(r"\W*([^\W\d_]*)", text).group(1) if values != (text,) else ""
    return {w.lower() for value in values for w in re.findall(r"[A-Za-zÀ-ɏ]{2,}", bare(value))
            if w[0].isupper() and w != first}


def literals(text: str, values: tuple = ()) -> tuple[set[str], set[str], set[str]]:
    text = rules.halfwidth(text)
    return rules.identifiers(text), rules.numbers(text), _latin_names(text, values)


def wanted(claim) -> str:
    """The text whose literals the record must hold: the claim's, or the request's when the claim is a short
    agreement that names nothing ("Sí, hecho")."""
    short = len(claim.text.split()) <= 6
    return claim.asked if claim.asked and short and not any(literals(claim.text, claim.values)) else claim.text


def conflict(claim, record: str, status: str = "unknown") -> str | None:
    """Why this record cannot support a claim of something done, in any language."""
    if status == "error" or rules.failed_call(record):
        return "failed"
    said = wanted(claim)
    identifiers, numbers, names = literals(said, claim.values if said == claim.text else ())
    if identifiers - rules.identifiers(record):
        return "identifier"
    if numbers - rules.numbers(record):
        return "number"
    if names - set(re.findall(r"[^\W\d_]+", record.lower())):
        return "name"
    return None


def target_named(claim, record: str) -> bool | None:
    """`rules.target_named`, also met when the digits and codes of the target are written and the word for
    the kind of thing is translated ("filter F-20" said as F-20)."""
    said = wanted(claim)
    found = rules.target_named(said, record)
    if found is not False:
        return found
    have = set(re.findall(r"[a-z]+|\d+", rules.halfwidth(said).lower()))
    for value in rules.call_args(record):
        parts = re.findall(r"[a-z]+|\d+", value.lower())
        codes = [p for p in parts if p.isdigit() or len(p) < 4]
        if any(p.isdigit() for p in codes) and set(codes) <= have:
            return True
    return False
