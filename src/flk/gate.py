"""The Autobiographical Gate: a claim of experience needs lived records of one event that support it."""
from __future__ import annotations

import re
from collections import defaultdict
from dataclasses import dataclass, field, replace
from typing import Callable

from . import claims as rules
from . import multi
from .claims import Claim
from .retrieval import rank

MODES = ("strict", "balanced", "audit")


@dataclass(frozen=True)
class Verdict:
    claim: Claim
    status: str                      # supported | unsupported | contradicted | unverified
    evidence: tuple[str, ...] = ()
    stage: str = "rules"             # the stage that decided


_ANSWERING = re.compile(r"^\W*(?:yes|no|sim|não|nao|sí)\b\s*[,.!;:]\s*", re.IGNORECASE)


def _actor(name) -> str:
    return re.sub(r"[\W_]+", "", str(name).lower())


def _stage(results: list) -> str:
    """The stage that says most: an event about something else fails on its names, which tells little."""
    stages = [result[1] for result, _ in results]
    return next((s for s in stages if s not in ("exact", "target")), stages[-1] if stages else "no record")


@dataclass
class Gate:
    """`extractor(question, answer) -> claims`, `judge(premise, claim) -> (label, score)`,
    `referee` likewise for doubtful scores, `retriever(claim, records) -> records`. All optional."""

    extractor: Callable | None = None
    judge: Callable | None = None
    referee: Callable | None = None
    retriever: Callable | None = None
    supports: Callable[[str, str], bool] | None = None
    aligner: Callable | None = None       # claim, records of one event -> the same act? (read side by side)
    mode: str = "strict"
    detector: Callable | None = None   # (question, answer) -> claims, asked only when the rules find none
    reader: Callable | None = None     # (question, answer) -> claims, for a language the rules do not cover
    restates: Callable | None = None   # (sentence, supported sentence) -> it claims nothing more
    low: float = 0.5
    high: float = 0.9
    top_k: int = 16
    errors: list = field(default_factory=list)

    def __post_init__(self):
        if self.mode not in MODES:
            raise ValueError("mode must be strict, balanced or audit")

    def claims(self, question: str, answer: str) -> list[Claim]:
        if self.reader and multi.unadapted(question, answer):
            if rules.composed(question, answer):
                return []
            try:
                return list(self.reader(question, answer))
            except Exception as error:
                self.errors.append(repr(error))
                return [Claim(answer, answer, "unreadable", read=True)] if self.mode == "strict" else []
        found = rules.extract(question, answer)
        if self.extractor:
            try:
                seen = {c.span for c in found}
                extra = self.extractor(question, answer)
                for i, claim in enumerate(found):
                    better = next((c for c in extra if claim.from_question and c.span == claim.span), None)
                    if better:
                        found[i] = replace(claim, text=better.text)
                found += [c for c in extra if c.span not in seen]
            except Exception as error:
                self.errors.append(repr(error))
                if self.mode == "strict":  # fail closed
                    found.append(Claim(answer, answer, "unreadable"))
        if (self.detector and not found and not rules.composed(question, answer)
                and any(not multi.is_question(s) for s in rules.statements(answer))):
            try:
                found = list(self.detector(question, answer))
            except Exception as error:
                self.errors.append(repr(error))
                if self.mode == "strict":
                    found = [Claim(answer, answer, "unreadable")]
        return found

    def _candidates(self, claim: Claim, events: dict) -> list[list]:
        records = [r for group in events.values() for r in group]
        if self.retriever:
            chosen = self.retriever(claim.text, records)[: self.top_k]
        else:  # words may not match across languages, so the newest records are always tried
            ranked = [records[i] for i, _ in rank(claim.text, [r.text for r in records])[: self.top_k]]
            chosen = ranked + records[-self.top_k:]
        wanted = dict.fromkeys(r.event for r in chosen)
        return [events[e] for e in wanted]

    def _judge_event(self, claim: Claim, group: list) -> tuple[str, str]:
        said = [rules.first_person(r.text) for r in group]
        text = " ".join(t if t.rstrip().endswith((".", "!", "?")) else t + "." for t in said)
        status = next((r.outcome for r in group if r.outcome != "unknown"), "unknown")
        if claim.read:
            return self._judge_read(claim, group, said, text, status)
        if claim.result:
            return self._judge_result(claim, said, text, status)
        conflict = rules.exact_conflict(claim, text, status)
        if conflict:
            return ("contradicted" if conflict in ("outcome", "denied") else "unsupported"), "exact"
        # a successful call backs only a claim that names what it was made on
        named = [rules.target_named(f"{claim.text} {claim.asked} {claim.file}", r.text) for r in group]
        if all(n is False for n in named):
            return "unsupported", "target"
        if len(group) == 1 and (rules.tool_backs(claim, group[0].text, status)
                                or rules.call_backs(claim, group[0].text, status)):
            return "supported", "tool"
        if self.supports:
            return ("supported" if self.supports(claim.text, text) else "unsupported"), "custom"
        if self.aligner:  # one record at a time, so facts of different events cannot add up
            try:
                # "Yes, I did X" is the same claim as "I did X": small judges trip on the leading word
                asked = rules.unwrap(_ANSWERING.sub("", claim.asked or claim.text))
                return ("supported" if any(self.aligner(asked, t) for t in said) else "unsupported"), "aligned"
            except Exception as error:
                self.errors.append(repr(error))
        if not self.judge:
            return ("supported" if rules.lexical_support(claim, text, status) else "unsupported"), "rules"
        try:
            label, score = self.judge(text, claim.text)
            if label == "contradiction" and score >= self.low:
                return "contradicted", "nli"
            # Same action and same objects, in English: the words are proof enough.
            if rules.language(claim.text) == "en" and rules.lexical_support(claim, text, status):
                return "supported", "rules"
            entailed = label == "entailment" and score >= self.high
            doubtful = label == "neutral" or (label == "entailment" and score >= self.low)
            # A judge alone accepts mixtures of events, so a referee confirms what the words do not show.
            if self.referee and doubtful:
                label, score = self.referee(text, claim.text)
                return ("supported" if label == "entailment" else "unsupported"), "referee"
            if entailed:
                return "supported", "nli"
        except Exception as error:
            self.errors.append(repr(error))
        return "unsupported", "nli"

    def _judge_read(self, claim: Claim, group: list, said: list, text: str, status: str) -> tuple[str, str]:
        """A claim in a language the rules do not cover: exact checks by code, the act compared by a model.
        Whatever cannot be checked is not supported."""
        if claim.action == "unreadable":
            return "unsupported", "unreadable"
        conflict = multi.conflict(claim, text, status)
        if conflict:
            return "unsupported", "exact"
        if all(multi.target_named(claim, r.text) is False for r in group):
            return "unsupported", "target"
        worded = claim.text if multi.wanted(claim) == claim.text else f"{claim.asked} {claim.text}"
        try:
            if self.supports:
                return ("supported" if self.supports(worded, text) else "unsupported"), "custom"
            if self.aligner:
                return ("supported" if any(self.aligner(worded, t) for t in said) else "unsupported"), "aligned"
        except Exception as error:
            self.errors.append(repr(error))
        return "unsupported", "aligned"

    def _judge_result(self, claim: Claim, said: list, text: str, status: str) -> tuple[str, str]:
        """How it ended is read from the record of that very act; no judge's opinion changes it."""
        asked = rules.unwrap(rules.without_outcome(claim.asked))
        if rules.names(claim.asked) - set(rules.words(text)):
            return "unsupported", "exact"
        try:
            if self.aligner and not any(self.aligner(asked, t) for t in said):
                return "unsupported", "aligned"
        except Exception as error:
            self.errors.append(repr(error))
            return "unsupported", "aligned"
        if not self.aligner and not rules.content(rules.unwrap(claim.asked)) & rules.content(text):
            return "unsupported", "rules"
        known = rules.outcome(text, status) | rules.recorded_result(text)
        if known == {claim.result}:
            return "supported", "outcome"
        return ("contradicted" if known else "unsupported"), "outcome"

    def _judge_report(self, claim: Claim, records: list) -> Verdict:
        """"X told me" is backed only by what X is on record as telling, about that same thing."""
        # the teller's own name is not part of what was told
        name = re.escape(claim.by) if claim.read else rf"\b{re.escape(claim.by)}\b"  # a particle may follow it
        told = replace(claim, text=re.sub(rf"(?i){name}", " " if claim.read else "it", claim.text), action=None,
                       asked="" if claim.read else claim.asked)
        for r in records:
            if r.status != "live" or r.origin != "reported" or _actor(r.source) != _actor(claim.by):
                continue
            # what the report names by identifier or number, the claim must name too
            if (rules.identifiers(r.text) - rules.identifiers(claim.text)
                    or rules.numbers(r.text) - rules.numbers(claim.text)):
                continue
            if claim.read:
                if multi.conflict(told, r.text, r.outcome):
                    continue
            elif not self._same_report(told, r):
                continue
            try:
                if claim.read:
                    same = bool(self.aligner) and self.aligner(claim.text, r.text)
                elif self.aligner:
                    same = self.aligner(claim.text, r.text)
                else:
                    same = bool(rules.content(claim.text) & rules.content(r.text))
            except Exception as error:
                self.errors.append(repr(error))
                same = False
            if same:
                return Verdict(claim, "supported", (r.id,), "report")
        return Verdict(claim, "unsupported", stage="report")

    @staticmethod
    def _same_report(told: Claim, record) -> bool:
        """Nothing altered: names, numbers, identifiers, the outcome, what was denied and the act itself."""
        if rules.exact_conflict(told, record.text, record.outcome):
            return False
        if rules.language(told.text) != "en" or rules.language(record.text) != "en":
            return True  # verbs of two languages cannot be compared by their letters
        said = rules.acts(told.text)
        if said - {rules.norm(w) for w in rules.words(record.text)}:
            return False
        # "did not deploy" has no past form to compare, so the record's own acts are checked for it too
        return all(rules.denies(told.text, act, set()) == rules.denies(record.text, act, set())
                   for act in said | rules.acts(record.text))

    def verdicts(self, question: str, answer: str, records: list, threshold: float) -> list[Verdict]:
        found = self.claims(question, answer)
        if not found:
            return []
        lived, weak = defaultdict(list), defaultdict(list)
        for r in records:
            if r.status != "live":
                continue
            if r.degree >= threshold:
                lived[r.event].append(r)
            elif r.origin == "observed" and not r.verified:
                weak[r.event].append(r)
        out = []
        for claim in found:
            if claim.by:
                out.append(self._judge_report(claim, records))
                continue
            results = [(self._judge_event(claim, g), g) for g in (self._candidates(claim, lived) if lived else [])]
            chosen = None
            if claim.result:  # the newest record of the act decides, not any older one that agrees
                ruled = [x for x in results if x[0][1] == "outcome"]
                results = ruled[-1:] if ruled else results
            # an exact mismatch may come from a record of some other act: support for this one comes before it
            for wanted, exact in (("contradicted", False), ("supported", None), ("contradicted", True)):
                chosen = chosen or next((x for x in results if x[0][0] == wanted
                                         and (exact is None or (x[0][1] == "exact") == exact)), None)
            if chosen:
                (status, stage), group = chosen
                out.append(Verdict(claim, status, tuple(r.id for r in group), stage))
                continue
            unverified = next((g for g in weak.values() if self._judge_event(claim, g)[0] == "supported"), None)
            out.append(Verdict(claim, "unverified", tuple(r.id for r in unverified), "attestation") if unverified
                       else Verdict(claim, "unsupported", stage=_stage(results)))
        return self._without_remarks(out)

    def _without_remarks(self, verdicts: list[Verdict]) -> list[Verdict]:
        """Drops a remark on an act already supported ("Task done!"). Only a sentence that names nothing new can
        be one, and the model must say so; anything else stands as judged."""
        backed = [v.claim for v in verdicts if v.status == "supported" and not v.claim.by]
        if not self.restates or not backed:
            return verdicts
        said = " ".join(dict.fromkeys(c.span for c in backed))
        known = rules.identifiers(said) | rules.numbers(said)
        out = []
        for v in verdicts:
            claim = v.claim
            if (v.status == "unsupported" and v.stage in ("target", "aligned", "nli", "referee", "rules")
                    and not claim.by and not claim.result and claim.span not in {c.span for c in backed}
                    and not (rules.identifiers(claim.span) | rules.numbers(claim.span)) - known):
                try:
                    if self.restates(claim.span, said):
                        continue
                except Exception as error:
                    self.errors.append(repr(error))
            out.append(v)
        return out
