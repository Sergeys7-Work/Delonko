"""Conservative full-phrase grammar for numeric facts and evidence."""

import re
from dataclasses import dataclass
from decimal import Decimal
from typing import Any

from domain import COUNTS, COUNT_COPULA, PARTICIPANTS_CONTEXT
from text_rules import NUM, normalize_unit, normalized, parse_number


@dataclass(frozen=True)
class Fact:
    """One supported assertion with a semantic key and explicit unit."""

    key: str
    value: Decimal
    unit: str | None


# The same semantic key is assigned only to explicitly supported
# equivalent forms, not to any string containing a broad keyword.
CLAIM_FORMS = [
    *[(m.key, m.claim_form()) for m in COUNTS],
    ('kits_issued', r'выдано # (?:продуктовых )?набор\w*|'
     r'набор\w* выдано #(?: (?:шт\.?|штук(?:а|и)?))?'),
    ('satisfaction', r'удовлетворенность(?: участников)? #'
     r'(?: балл\w*)?'),
    ('volunteers_trained', r'обучен[оыа] # волонтер\w*|'
     r'волонтер\w* обучено #(?: человек| чел\.?)?'),
    ('specialists_trained', r'обучен[оыа] # специалист\w*|'
     r'специалист\w* обучено #(?: человек| чел\.?)?'),
    ('recycling_collected', r'собрано # кг вторсыр\w*|'
     r'вторсыр\w* собрано # кг'),
    *[(key, rf'(?:(?:количество|число) )?{noun} (?:{COUNT_COPULA} )?#'
      rf'(?: человек| чел\.?)?|# {noun}')
      for key, _, noun in PARTICIPANTS_CONTEXT],
    ('participants', rf'(?:(?:количество|число) )?участник\w* '
     rf'(?:{COUNT_COPULA} )?#'
     r'(?: человек| чел\.?)?|'
     r'# (?:участник\w*|человек|чел\.?)'),
    ('quality', r'качество(?: работы)?(?: оценено на)? #'
     rf'(?: балл\w*)?|оценка(?: качества)? (?:{COUNT_COPULA} )?#'
     r'(?: балл\w*)?'),
    ('families', r'семей охвачено #|охвачено # семей'),
    ('burnout', r'(?:оценка )?риск\w* выгоран\w* #(?: балл\w*)?'),
    ('hours', r'час\w* заняти\w* (?:было )?#|# час\w* заняти\w*'),
]
RECORD_FORMS = [
    *[(m.key, m.record_form()) for m in COUNTS],
    ('kits_issued', r'наборы выданы|выданные (?:продуктовые )?наборы|'
     r'выдано (?:продуктовых )?наборов|наборов выдано'),
    ('satisfaction', r'удовлетворенность(?: участников)?'),
    ('volunteers_trained', r'волонтер\w* обучен\w*|обучено волонтеров'),
    ('specialists_trained', r'специалист\w* обучен\w*|'
     r'обучено специалистов'),
    ('recycling_collected', r'вторсырье|вторсырье собрано|'
     r'собранное вторсырье'),
    *[(key, rf'(?:(?:количество|число) )?{noun}')
      for key, _, noun in PARTICIPANTS_CONTEXT],
    ('participants', r'участники|количество участников'),
    ('quality', r'качество(?: работы)?|оценка качества'),
    ('families', r'семей охвачено|охвачено семей'),
    ('burnout', r'(?:оценка )?риск\w* выгоран\w*'),
    ('hours', r'час\w* заняти\w*'),
]

# Dimensional guard for claims whose unit is implicit in a known noun.
DEFAULT_UNITS = {
    **{m.key: 'шт' for m in COUNTS},
    **{key: 'чел' for key, _, _ in PARTICIPANTS_CONTEXT},
    'kits_issued': 'набор',
    'satisfaction': 'балл', 'volunteers_trained': 'чел',
    'specialists_trained': 'чел', 'recycling_collected': 'кг',
    'participants': 'чел', 'quality': 'балл',
    'families': 'семья', 'burnout': 'балл',
    'review_count': 'шт', 'hours': 'час',
}


def clean_phrase(text: str) -> str:
    """Normalize a phrase without discarding operators or negation."""
    text = re.sub(r'\s+', ' ', normalized(text)).strip().rstrip('.!')
    return re.sub(r'(?<=\w)(?::\s*|\s+[—–]\s+)', ' ', text)


def key_for(text: str, forms: list[tuple[str, str]]) -> str | None:
    """Match a complete phrase against the controlled grammar."""
    return next((key for key, pattern in forms
                 if re.fullmatch(pattern, text)), None)


def numeric(value: Any) -> Decimal | None:
    """Return a finite real number or None for invalid input."""
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return None
    result = Decimal(str(value))
    return result if result.is_finite() else None


def parse_atomic(
    text: str, rating_max: int | float | None = 5,
) -> Fact | None:
    """Parse one signed, fully supported assertion; otherwise abstain."""
    text = clean_phrase(text)
    # A scale is a unit expression, never a second fact.
    scale = re.search(r'(?<=\d)(?:\s*/\s*|\s+балл\w*\s+из\s+)(\d+)$', text)
    if scale:
        if (rating_max is None
                or Decimal(scale[1]) != Decimal(str(rating_max))):
            return None
        text = text[:scale.start()]
    matches = list(NUM.finditer(text))
    if len(matches) != 1:
        return None
    m = matches[0]
    try:
        value = parse_number(m.group())
    except ValueError:
        return None
    if not value.is_finite():
        return None
    pattern = text[:m.start()] + '#' + text[m.end():]
    key = key_for(pattern, CLAIM_FORMS)
    if key is None and not scale:
        # Full exact nominal label, never a partial keyword match.
        nominal = re.fullmatch(
            rf'((?:число|количество) [а-я-]+(?: [а-я-]+)??)'
            rf'(?: {COUNT_COPULA})? #', pattern
        )
        if nominal and not re.search(
            r'\b(?:не|или|если|более|менее|около|почти|план\w*|факт\w*)\b',
            nominal[1],
        ):
            key = 'literal:' + nominal[1]
    if not key or (scale and DEFAULT_UNITS.get(key) != 'балл'):
        return None
    unit = next((normalize_unit(word) for word in text[m.end():].split()
                 if normalize_unit(word)), None)
    return Fact(key, value, 'балл' if scale else unit)


def parse_claim(
    text: str, rating_max: int | float | None = 5,
) -> list[Fact] | None:
    """Accept only complete clauses with fully represented relationships."""
    text = clean_phrase(text)
    # Beneficiaries of a specific action are not total participants.
    # The public record schema cannot express this relation reliably.
    parts = re.split(r'\s+и\s+|[,;](?!\d)|(?<=[.!?])\s+', text)
    facts = [parse_atomic(part, rating_max) for part in parts]
    if not facts or any(fact is None for fact in facts):
        return None
    return [fact for fact in facts if fact is not None]


def compatible(
    fact: Fact, record: dict[str, Any], catalog: dict[str, Any],
) -> bool:
    """Check semantic identity and explicitly supplied dimensions."""
    name = clean_phrase(str(record.get('name', '')))
    key = key_for(name, RECORD_FORMS)
    if key is None and fact.key == 'literal:' + name:
        key = fact.key
    if key != fact.key or record.get('id') is None:
        return False
    unit = record.get('unit')
    kind = record.get('indicator_type')
    if kind is not None and kind != metric_kind(fact.key):
        return False
    if unit is not None and str(unit).strip():
        expected = fact.unit or DEFAULT_UNITS.get(fact.key)
        actual = normalize_unit(str(unit), catalog['units'])
        if actual not in catalog['units']:
            return False
        if fact.key.startswith('literal:'):
            label = fact.key.removeprefix('literal:')
            person_count = re.search(
                r'\b(?:детей|ребят|людей|подопечн\w*|посетител\w*|'
                r'участник\w*|волонтер\w*|специалист\w*)\b', label
            )
            if actual not in ({'чел'} if person_count
                              else {'шт', 'чел', 'набор', 'семья'}):
                return False
        # A piece count and a set count have the same dimension only
        # for the explicitly identified object 'issued kits'.
        both_kit_counts = (fact.key == 'kits_issued'
                           and {actual, expected} <= {'набор', 'шт'})
        if expected is not None and actual != expected and not both_kit_counts:
            return False
    value = numeric(record.get('value'))
    return value is not None and valid_value(fact.key, value, catalog)


def metric_kind(key: str) -> str:
    """Expected dimension independent of explicit unit tokens."""
    return ('качественный' if DEFAULT_UNITS.get(key) == 'балл'
            else 'количественный')


def valid_value(key: str, value: Decimal, catalog: dict[str, Any]) -> bool:
    """Reject non-finite, negative and out-of-scale values as evidence."""
    if not value.is_finite() or value < 0:
        return False
    bounds = catalog['indicator_types'][metric_kind(key)]
    lower, upper = bounds['min'], bounds['max']
    return ((lower is None or value >= Decimal(str(lower)))
            and (upper is None or value <= Decimal(str(upper))))
