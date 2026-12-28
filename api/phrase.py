"""Turns a sentence, in English or French, into criteria. No AI: a dictionary and a few patterns.

The rule that matters: every word that was not understood is reported. Ignoring "without"
or an unknown disease in silence would give a wrong number that looks right.
"""

import re
import unicodedata

from pydantic import BaseModel

from api.catalog import Catalog, Item
from pipeline.cohort import Age, Criterion, Diagnosis, Drug, Lab, Sex


class Phrase(BaseModel):
    criteria: list[Criterion]
    not_understood: list[str]
    too_rare: list[str]  # catalog codes left out because fewer than 10 patients have them
    threshold_guessed: bool  # a lab test was named without a value


_FILLER = set("""
a all an and any are as at been by count did do find for from give had has have how in is least many me more much number of on one or
patient patient's patients people person persons show taking taken takes take than that the their them then these they this to treated
treatment treated under use uses using were what when where which who with diagnosed diagnosis suffering suffer living test tests
result results level levels value values started start starting starts first date drug year years old aged age after once ever
j ai au aux avec avoir ayant ayants bilan ce ces cette combien compte compter dans de debut des dont du en est et eu eue eus il ils la le les leur
leurs l d lors malade malades moins nombre on ont ou ou par personne personnes plus pour pris prenant prennent prend prendre
qu que qui quel quelle quels quelles qu'ils s sa se ses son sont souffrant souffrent sous sur traite traites traitee traitees traitement un une
diagnostic diagnostique diagnostiques atteint atteints atteinte atteintes analyse analyses resultat resultats taux niveau valeur valeurs
commence commencent commencer premiere premier date medicament ans an annee annees age ages agee agees apres quand cherche chercher
liste montre montrer trouve trouver tous toutes tout toute c n y t adulte jour jours
""".split())
_NEGATIONS = {"sans", "pas", "without", "not", "no", "non", "never", "jamais", "except", "sauf", "excluding", "aucun", "aucune", "ni", "neither"}
_WOMEN = {"femme", "women", "woman", "female", "feminin", "fille", "girl"}
_MEN = {"homme", "men", "man", "male", "masculin", "garcon", "boy"}
_ADULTS = {"adulte", "adult"}
_CHILDREN = {"enfant", "child", "children", "kid", "mineur", "minor"}

# "medicine for cholesterol" is about a drug, not about a cholesterol result.
_MEDICINE = r"(?:medicaments?|medications?|medicines?|drugs?|pills?|tablets?|pilules?|cachets?|comprimes?|remedes?|traitements?(?= contre)|treatments?(?= against))"
_PURPOSE = (rf"\b{_MEDICINE}\s+(?:contre|pour|for|against|to treat|to lower)\b"
            r"(?:(?!\s(?:et|and|ou|or|mais|but|avec|with|ayant|who|qui|over|after|apres|since|depuis|when|quand)\b)[^,;.])*")
_NUMBER = r"(\d+(?:[.,]\d+)?)"
_OVER = r"(?:plus de|over|above|older than|more than|greater than|higher than|exceeding|au dessus de|superieure?s? a|depassant|>)"
_UNDER = r"(?:moins de|under|below|younger than|less than|lower than|en dessous de|inferieure?s? a|<)"
_AT_LEAST = r"(?:au moins|at least|minimum|>=|a partir de|des)"
_YEARS = r"(?:ans|years old|years of age|year olds|years|yo)"
_OR_MORE = r"(?:ou plus|et plus|or over|or older|or more|and over|and older)"
_THRESHOLD = re.compile(rf"^\W*(?:(?:is|was|est|etait|a|level|levels|result|results|value|taux|de|of)\s+)*({_AT_LEAST}|{_OVER}|{_UNDER})\s*{_NUMBER}")


def _tidy(text: str) -> str:
    return unicodedata.normalize("NFC", text.replace("’", "'").replace("≥", ">=").replace("≤", "<="))


def _plain(text: str) -> str:
    text = unicodedata.normalize("NFD", _tidy(text).lower())
    return "".join(c for c in text if not unicodedata.combining(c)).replace("-dess", " dess")


def _stem(word: str) -> str:
    return word[:-1] if len(word) > 3 and word[-1] in "sx" and not word.endswith("ss") else word


def _words(text: str) -> list[str]:
    return [_stem(word) for word in re.findall(r"[a-z0-9]+", _plain(text))]


def is_negation(words: str) -> bool:
    return any(word in _NEGATIONS for word in re.findall(r"[a-z0-9]+", _plain(words)))


def names_medicine(words: str) -> bool:
    return bool(re.search(rf"\b{_MEDICINE}\b", _plain(words)))


def understand(text: str, catalog: Catalog) -> Phrase:
    return _Reader(text, catalog).read()


class _Reader:
    """Reads a sentence from the most precise patterns to the least, blanking what is understood."""

    def __init__(self, text: str, catalog: Catalog):
        self.typed = f" {_tidy(text)} "
        self.text = f" {_plain(text)} "
        self.catalog = catalog
        self.found: list[tuple[int, int, Criterion]] = []  # start, end, criterion
        self.too_rare: list[str] = []
        self.not_understood: list[str] = []
        self.threshold_guessed = False

    def read(self) -> Phrase:
        self.original = self.text
        self._take_negations()
        self._report(_PURPOSE)
        self._take_ages()
        self._take_terms()
        self._take_groups()
        self._link_to_drug()
        self._drop_sex_when_both()
        for match in re.finditer(r"[a-z0-9][a-z0-9.,'%/-]*", self.text):
            parts = [part for part in re.split(r"['-]", match.group().strip(".,'-")) if part]
            if parts and not all(p in _FILLER or _stem(p) in _FILLER for p in parts):
                self.not_understood.append(self._as_typed(match).strip(".,'-"))
        criteria = [criterion for _, _, criterion in self._merge_alternatives()]
        return Phrase(criteria=criteria, not_understood=list(dict.fromkeys(self.not_understood)),
                      too_rare=self.too_rare, threshold_guessed=self.threshold_guessed)

    def _as_typed(self, match: re.Match) -> str:
        """The user's own spelling, with accents and capitals."""
        return self.typed[slice(*match.span())] if len(self.typed) == len(self.text) else match.group()

    def _blank(self, start: int, end: int) -> None:
        self.text = self.text[:start] + " " * (end - start) + self.text[end:]

    def _report(self, pattern: str) -> None:
        """Sets aside words we recognise but cannot use, whole."""
        for match in list(re.finditer(pattern, self.text)):
            self.not_understood.append(self._as_typed(match).strip())
            self._blank(*match.span())

    def _take_negations(self) -> None:
        """ "without asthma" cannot be expressed as a criterion: report it whole, up to the next link word."""
        link = r"\s(?:et|and|mais|but|avec|with|ayant|who|qui)\b"
        self._report(rf"\b(?:{'|'.join(_NEGATIONS)})\b(?:(?!{link})[^,;.])*")

    def _take_ages(self) -> None:
        def take(pattern: str, *make) -> None:
            for match in list(re.finditer(pattern, self.text)):
                for build in make:
                    self._add_age(match, *build(match))
                self._blank(*match.span())

        whole = r"(\d{1,3})"
        take(rf"(?:entre|between|from|de)\s+{whole}\s+(?:et|and|to|a)\s+{whole}\s*{_YEARS}?\b", lambda m: (">=", int(m[1])), lambda m: ("<", int(m[2]) + 1))
        take(rf"{whole}\s*(?:{_YEARS})?\s*{_OR_MORE}\s*(?:{_YEARS}\b)?", lambda m: (">=", int(m[1])))
        take(rf"{_AT_LEAST}\s+{whole}\s*{_YEARS}\b", lambda m: (">=", int(m[1])))
        take(rf"{_OVER}\s*{whole}\s*{_YEARS}\b", lambda m: (">=", int(m[1]) + 1))
        take(rf"{_UNDER}\s*{whole}\s*{_YEARS}\b", lambda m: ("<", int(m[1])))
        take(rf"\b(?:aged|ages?|agee?s?)\s+(?:de\s+)?{_OVER}\s*{whole}\b", lambda m: (">=", int(m[1]) + 1))
        take(rf"\b(?:aged|ages?|agee?s?)\s+(?:de\s+)?{_UNDER}\s*{whole}\b", lambda m: ("<", int(m[1])))
        take(rf"\b(?:older than|(?:wom[ae]n|m[ae]n|patients|people|adults)\s+over)\s+{whole}\b(?!\s*(?:%|mg|mmol|mm|kg|g/|[.,]\d))", lambda m: (">=", int(m[1]) + 1))

    def _add_age(self, match: re.Match, op: str, value: int) -> None:
        self.found.append((*match.span(), Age(op=op, value=min(value, 90))))
        # "women over 60": the group word was read with the age, keep it for later.
        for group, sex in ((_WOMEN, "female"), (_MEN, "male")):
            if set(_words(match.group())) & group:
                self.found.append((*match.span(), Sex(value=sex)))

    def _take_terms(self) -> None:
        """Longest names first, so that "breast cancer" wins over a shorter word."""
        vocabulary: dict[tuple[str, ...], dict[str, list[Item]]] = {}
        for kind in ("diagnosis", "drug", "lab"):
            for item in getattr(self.catalog, kind):
                for name in {re.sub(r"\(.*?\)", "", item.en), re.sub(r"\(.*?\)", "", item.fr), *item.synonyms}:
                    if key := tuple(_words(name)):
                        items = vocabulary.setdefault(key, {}).setdefault(kind, [])
                        if item not in items:
                            items.append(item)
        for size in range(max(map(len, vocabulary)), 0, -1):
            tokens = [(m.start(), m.end(), _stem(m.group())) for m in re.finditer(r"[a-z0-9]+", self.text)]
            index = 0
            while index + size <= len(tokens):
                window = tokens[index : index + size]
                kinds = vocabulary.get(tuple(word for *_, word in window))
                if kinds and not self.text[window[0][0] : window[-1][1]].count(","):
                    self._add_term(window[0][0], window[-1][1], *next(iter(kinds.items())))
                    index += size
                else:
                    index += 1

    def _add_term(self, start: int, end: int, kind: str, items: list[Item]) -> None:
        medicine = kind != "drug" and re.match(rf"\W+(?:lowering\W+)?{_MEDICINE}\b", self.text[end:])
        if medicine:  # "cholesterol pills"
            self._report(re.escape(self.text[start : end + medicine.end()]))
            return
        common = [item for item in items if item.patients is not None]
        if not common:
            self._blank(start, end)
            self.too_rare += [item.code for item in items]
            return
        self.too_rare += [item.code for item in items if item.patients is None]
        codes = [item.code for item in common]
        if kind == "diagnosis":
            criterion = Diagnosis(codes=codes)
        elif kind == "drug":
            criterion = Drug(names=codes)
        else:
            op, value = ">", common[0].typical or 0
            if threshold := _THRESHOLD.match(self.text[end:]):
                sign, number = threshold[1], float(threshold[2].replace(",", "."))
                op, value = (">=" if re.fullmatch(_AT_LEAST, sign) else "<" if re.fullmatch(_UNDER, sign) else ">"), number
                unit = re.match(r"\s*(%|[a-z]+[0-9]*/[a-z0-9]+|mm ?hg|kg)", self.text[end + threshold.end() :])
                end += threshold.end() + (unit.end() if unit else 0)
            else:
                self.threshold_guessed = True
            criterion = Lab(code=common[0].code, op=op, value=value)
        self._blank(start, end)
        self.found.append((start, end, criterion))

    def _take_groups(self) -> None:
        for match in list(re.finditer(r"[a-z0-9]+", self.text)):
            word = _stem(match.group())
            for group, criterion in ((_WOMEN, Sex(value="female")), (_MEN, Sex(value="male")),
                                     (_ADULTS, Age(op=">=", value=18)), (_CHILDREN, Age(op="<", value=18))):
                if word in group:
                    self.found.append((*match.span(), criterion))
                    self._blank(*match.span())

    def _drop_sex_when_both(self) -> None:
        """ "men and women" means everybody, not patients who are both."""
        if len({criterion.value for *_, criterion in self.found if isinstance(criterion, Sex)}) > 1:
            self.found = [found for found in self.found if not isinstance(found[2], Sex)]

    def _link_to_drug(self) -> None:
        """ "after starting metformin", "when they started metformin"."""
        drugs = [start for start, _, criterion in self.found if isinstance(criterion, Drug)]
        if not drugs:
            return
        after = [m.start() for m in re.finditer(r"\b(after|since|apres|depuis)\b", self.original)]
        beginning = [m.start() for m in re.finditer(r"\b(when|quand|lorsqu|au debut|at the start|at start)\b", self.original)]
        for index, (start, end, criterion) in enumerate(self.found):
            if isinstance(criterion, Lab) and any(position > start for position in after):
                self.found[index] = (start, end, criterion.model_copy(update={"when": "after_drug"}))
            if isinstance(criterion, Age) and any(position > start for position in beginning):
                self.found[index] = (start, end, criterion.model_copy(update={"when": "drug_start"}))

    def _merge_alternatives(self) -> list[tuple[int, int, Criterion]]:
        """ "asthma or COPD" becomes one criterion, "asthma and COPD" stays two."""
        merged: list[tuple[int, int, Criterion]] = []
        for start, end, criterion in sorted(self.found, key=lambda f: f[0]):
            if merged:
                before_start, before_end, before = merged[-1]
                linked = re.fullmatch(r"\W*(or|ou)\W+(?:(?:of|the|de|du|la|le|l|d|une?|an?)\W+)*", self.original[before_end:start])
                field = {Diagnosis: "codes", Drug: "names"}.get(type(criterion))
                if linked and field and type(before) is type(criterion):
                    together = list(dict.fromkeys(getattr(before, field) + getattr(criterion, field)))
                    merged[-1] = (before_start, end, criterion.model_copy(update={field: together}))
                    continue
            if criterion not in [kept for *_, kept in merged]:
                merged.append((start, end, criterion))
        return merged
