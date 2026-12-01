"""Finite Russian numeric grammar and independent measurement binding."""

import math
import re
from decimal import Decimal
from typing import Any, Iterator

from domain import COUNTS, PARTICIPANTS_CONTEXT

ONES = dict(zip(
    'ноль один два три четыре пять шесть семь восемь девять'.split(),
    range(10),
))
ONES.update({'одна': 1, 'две': 2, 'одно': 1, 'пяти': 5, 'пятью': 5,
             'шести': 6, 'шестью': 6, 'семи': 7,
             'восьми': 8, 'восемью': 8, 'девяти': 9, 'девятью': 9})
TEENS = dict(zip(
    ('десять одиннадцать двенадцать тринадцать четырнадцать '
     'пятнадцать шестнадцать семнадцать восемнадцать девятнадцать').split(),
    range(10, 20),
))
TENS = dict(zip(
    ('двадцать тридцать сорок пятьдесят шестьдесят семьдесят '
     'восемьдесят девяносто').split(), range(20, 100, 10),
))
HUNDREDS = dict(zip(
    ('сто двести триста четыреста пятьсот шестьсот семьсот '
     'восемьсот девятьсот').split(), range(100, 1000, 100),
))
WORDS = ONES | TEENS | TENS | HUNDREDS
WORD = '(?:' + '|'.join(sorted(WORDS, key=len, reverse=True)) + ')'
DIGITS = r'(?:\d{1,3}(?:[ \u00a0\u202f]\d{3})+|\d+)(?:[.,]\d+)?'
NUM = re.compile(
    r'(?<!\w)(?:[+−-]?' + DIGITS + r'|(?:минус\s+)?' + WORD
    + r'(?:\s+' + WORD + r')*)(?!\w)'
)
UNITS = [
    ('чел', r'чел\.?|человек(?:а|ов)?'),
    ('балл', r'балл(?:а|ов)?'),
    ('кг', r'кг|килограмм(?:а|ов|ы)?'),
    ('шт', r'шт\.?|штук(?:а|и)?'),
    ('набор', r'набор(?:а|ов|ы)?'),
    ('семья', r'сем(?:ья|ьи|ей)'),
]
# A label describes an object, not a physical unit. Stronger labels
# precede generic ones when they start at the same position.
LABELS = [
    ('Удовлетворённость', r'удовлетворенн\w*', True),
    ('Риск выгорания', r'риск\w*\s+выгоран\w*', True),
    ('Оценка качества', r'качеств\w*|оценк\w*', True),
    ('Специалисты', r'специалист\w*', False),
    ('Волонтёры', r'волонтер\w*', False),
    ('Наборы', r'набор\w*', False),
    ('Вторсырьё', r'вторсыр\w*', False),
    *[(label, pattern, False)
      for _, label, pattern in PARTICIPANTS_CONTEXT],
    ('Участники', r'участник\w*|дет(?:ей|и|ям)|чел\.?|человек\w*',
     False),
    *[(metric.label, metric.noun, False) for metric in COUNTS],
    ('Семьи', r'сем(?:ья|ьи|ей|ью|ьям|ьями|ьях)', False),
    ('Часы занятий', r'час\w*\s+заняти\w*', False),
]
BOUNDARY = (r'\r?\n+|[,;](?!\d)|(?<=[.!?])(?!\s+(?:\d|и\s))\s+'
            r'|\s+и\s+')
OBJECT_ACTION = (r'(?:получил\w*|раздал\w*|раздали|выдал\w*|выдали|'
                 r'собрал\w*|купил\w*|приобрел\w*|передал\w*)')
ASSERTION = re.compile(
    r'\b(?:проведен\w*|выдан\w*|собран\w*|обучен\w*|'
    r'охвачен\w*|составил\w*|пришл\w*|приняли участие|участие приняли|'
    r'помощь получили|получили помощь|состоял\w*|подготовил\w*|'
    + OBJECT_ACTION + r')\b'
)
MODALITY = re.compile(
    r'\b(?:если|план\w*|запланир\w*|предстоит|будет|будут|не|'
    r'отмен\w*|предполаг\w*|возможно|ожида\w*|намеч\w*|'
    r'запрош\w*|перенес\w*|заявок|заявк\w*|остал\w*|'
    r'более|менее|почти|'
    r'около|примерно|приблизительно|нужно|необходимо|требуется|'
    r'приглаш\w*|зарегистрир\w*|вместо)\b'
)


def measurement_clauses(text: str) -> Iterator[tuple[str, bool, bool]]:
    """Preserve a shared predicate and non-factual scope across lists."""
    # Propagate a common missing-value predicate only across nominal
    # heads, not across unrelated sentences or clauses containing numbers.
    def expand_missing(m: re.Match[str]) -> str:
        heads = re.split(r'\s+и\s+|,\s*', m[1])
        if len(heads) < 2 or any(NUM.search(h) for h in heads):
            return m[0]
        if not all(re.fullmatch(r'\s*(?:(?:число|количество)\s+)?'
                               r'[а-я-]+\s*', h) for h in heads):
            return m[0]
        return '; '.join(f'{h.strip()} {m[2]}' for h in heads)

    text = re.sub(
        r'([^;.!?\n]+?)\s+'
        r'(не указан[аы]?|неизвестно|нет данных)(?=[.;!?\n]|$)',
        expand_missing, text,
    )
    # A replacement has a separate completed predicate; keep both values
    # without assigning the superseded quantity to the completed action.
    text = re.sub(
        r'(\bвместо\s+[^;.!?\n]+?)(\s+)(?=проведен\w*|выдан\w*|'
        r'собран\w*|обучен\w*|пришл\w*|состоял\w*)',
        r'\1; ', text,
    )
    parts = re.split('(' + BOUNDARY + ')', text)
    action, modal, header_scope = False, False, False
    for i in range(0, len(parts), 2):
        clause = parts[i]
        boundary = parts[i - 1] if i else ''
        separator = boundary.strip()
        line_continuation = ('\n' in boundary
                             and boundary.count('\n') == 1)
        if separator != 'и':
            action = False
        asserted = bool(ASSERTION.search(clause))
        if separator not in ('и', ',', ';'):
            modal = False
            if not line_continuation:
                header_scope = False
        if re.match(r'\s*(?:план\w*|ожидаем\w*|предполагаем\w*)\s*:',
                    clause):
            header_scope = True
        if (separator == ';' and asserted and not header_scope
                or re.match(r'\s*(?:факт(?:ически)?|выполнено)'
                            r'(?:\s*:|\s+)', clause)):
            modal, header_scope = False, False
        action = action or asserted
        modal = header_scope or modal or bool(MODALITY.search(clause))
        yield clause, action, modal


def normalized(text: str) -> str:
    """Normalize case, the letter ё and Unicode minus."""
    return text.casefold().replace('ё', 'е').replace('−', '-')


def parse_number(token: str) -> Decimal:
    """Read digits or a grammatical cardinal up to 999 in words."""
    token = normalized(token)
    if re.fullmatch(r'[+-]?' + DIGITS, token):
        return Decimal(re.sub(r'\s', '', token).replace(',', '.'))
    words = token.split()
    sign = -1 if words and words[0] == 'минус' else 1
    if sign == -1:
        words = words[1:]
    result = 0
    if words and words[0] in HUNDREDS:
        result += HUNDREDS[words.pop(0)]
    if words and words[0] in TENS:
        result += TENS[words.pop(0)]
        if words and words[0] in ONES and ONES[words[0]] != 0:
            result += ONES[words.pop(0)]
    elif words and words[0] in (ONES | TEENS):
        result += WORDS[words.pop(0)]
    if words:
        raise ValueError(f'Unsupported numeric expression: {token}')
    return Decimal(sign * result)


def remove_metadata(text: str) -> str:
    """Remove dates and times, but preserve measurement signs."""
    text = re.sub(r'\b\d{4}-\d{2}-\d{2}\b', ' ', text)
    text = re.sub(r'№\s*\d+(?:[-/]\d+)*', ' ', text)
    text = re.sub(r'\b\d{1,2}[./-]\d{1,2}[./-]\d{2,4}\b', ' ', text)
    text = re.sub(
        r'\b\d{1,2}\s+(?:января|февраля|марта|апреля|мая|июня|'
        r'июля|августа|сентября|октября|ноября|декабря)\b', ' ', text,
    )
    text = re.sub(r'\b\d{4}\s+(?:год\w*\b|гг?\.(?!\w))', ' ', text)
    return re.sub(r'\b\d{1,2}:\d{2}(?::\d{2})?\b', ' ', text)


def find_labels(text: str) -> list[tuple[int, int, str, bool]]:
    """Locate labels with character offsets, preferring specific phrases."""
    found = []
    for name, pattern, qualitative in LABELS:
        for match in re.finditer(r'\b(?:' + pattern + r')\b', text):
            if any(match.start() < end and start < match.end()
                   for start, end, _, _ in found):
                continue
            found.append((match.start(), match.end(), name, qualitative))
    return sorted(found)


def normalize_unit(text: str, units: list[str] | None = None) -> str | None:
    """Normalize only explicitly supplied units from the unit vocabulary."""
    for unit, pattern in UNITS:
        if re.fullmatch(pattern, normalized(text).strip()):
            return unit
    canonical = normalized(text).strip()
    if units is not None and canonical in units:
        return canonical
    return None


def extract_measurements(
    text: str, units: list[str], rating_max: int | float | None = 5,
) -> list[dict[str, Any]]:
    """Bind numeric spans to nearby explicit labels and unit tokens."""
    result = []
    unit_patterns = [re.escape(u) for u in sorted(units, key=len,
                                                   reverse=True)]
    unit_patterns += [p for _, p in UNITS]
    cleaned = remove_metadata(normalized(text))
    for clause, has_action, modality in measurement_clauses(cleaned):
        # Mixed or written scales above the supported range are not
        # decomposed into misleading partial values.
        if re.search(r'\b(?:тысяч\w*|миллион\w*|миллиард\w*)\b',
                     clause):
            continue
        matches = list(NUM.finditer(clause))
        if any(not clause[a.end():b.start()].strip()
               for a, b in zip(matches, matches[1:])):
            continue
        labels = find_labels(clause)
        if (not matches and len(labels) == 1
                and re.search(r'\b(?:не указано|не указан[аы]?|неизвестно|'
                              r'нет данных)\b', clause)):
            _, _, name, qualitative = labels[0]
            result.append({'name': name, 'indicator_type': (
                'качественный' if qualitative else 'количественный'),
                'value': None, 'unit': None})
        consumed = set()
        skipped = set()
        for index, match in enumerate(matches):
            if index in skipped:
                continue
            scale = None
            if index + 1 < len(matches):
                following = matches[index + 1]
                gap = clause[match.end():following.start()]
                # A range cannot be represented faithfully by a scalar.
                if (re.fullmatch(r'\s*(?:[–—-]|до)\s*', gap)
                        or (not gap.strip()
                            and following.group().startswith('-'))):
                    skipped.add(index + 1)
                    continue
                scale = re.fullmatch(r'\s*(?:балл\w*\s+)?(?:/|из)\s*', gap)
                if scale:
                    skipped.add(index + 1)
                    try:
                        denominator = parse_number(following.group())
                    except ValueError:
                        continue
                    if re.match(r'\s+[а-я]+', clause[following.end():]):
                        continue
                    if (rating_max is None
                            or denominator != Decimal(str(rating_max))):
                        continue
            previous = matches[index - 1].end() if index else 0
            before = clause[previous:match.start()]
            if index and re.search(r'(?:/|\bиз)\s*$', before):
                continue
            end = (matches[index + 1].start()
                   if index + 1 < len(matches) else len(clause))
            after = clause[match.end():end]
            # A label on the right can belong to the next number. Do not
            # steal it when the current value already has a left label.
            left = [x for x in labels if previous <= x[0]
                    and x[1] <= match.start() and x not in consumed]
            right = [x for x in labels if match.end() <= x[0]
                     and x[1] <= end and x not in consumed]
            unit_match = re.match(
                r'\s*(?:[а-я]+(?:ых|их|ого|его|ому|ему|ыми|ими)\s+)?'
                r'(?P<unit>' + '|'.join(unit_patterns) + r')(?![\w/])',
                after,
            )
            unit = (normalize_unit(unit_match.group('unit'), units)
                    if unit_match else None)
            if unit is None:
                prefix_unit = re.search(
                    r'\((?P<unit>' + '|'.join(unit_patterns)
                    + r')\)\s*[:—–]?\s*$', before,
                )
                if prefix_unit:
                    unit = normalize_unit(prefix_unit.group('unit'), units)
            if unit not in units:
                unit = None
            label = None
            if left and right:
                # Explicit unit/noun after a number, except where that
                # noun is adjacent to the next number and the left is
                # already an adequate label.
                candidate = right[0]
                tail = clause[candidate[1]:end].strip()
                if (index + 1 < len(matches) and not tail
                        and candidate[2] != left[-1][2]):
                    label = left[-1]
                    if (unit_match and match.end() + unit_match.end()
                            >= candidate[1]):
                        unit = None
                elif (unit == 'чел' and candidate[2] == 'Участники'
                      and left[-1][2].startswith(('Участники ', 'Волонтёры',
                                                  'Специалисты'))):
                    label = left[-1]
                    consumed.add(candidate)
                elif left[-1][3] and candidate[2] == 'Оценка качества':
                    label = left[-1]
                else:
                    label = candidate
            elif right:
                label = right[0]
            elif left:
                label = left[-1]
                # A transitive predicate separates the subject from its
                # counted direct object, even if the object is unknown.
                between = clause[label[1]:match.start()]
                if (re.search(r'\b' + OBJECT_ACTION + r'\b', between)
                        and re.match(r'\s+[а-я]+', after)
                        and unit not in ('чел', 'балл')):
                    label = None
            if unit == 'балл':
                qualitative_labels = [x for x in left + right if x[3]]
                if qualitative_labels:
                    label = qualitative_labels[-1]
                elif label and not label[3] and label[2] != 'Отзывы':
                    label = None
            name, qualitative = (label[2:] if label else (None, False))
            # Do not silently interpret a part/total count as a rating.
            if scale:
                if label and not qualitative:
                    continue
                if not label and unit not in (None, 'балл'):
                    continue
                if not name:
                    # Only a bare scale can be interpreted without a label.
                    # The scalar schema cannot express a part/total count.
                    if (clause[:match.start()].strip()
                            or clause[following.end():].strip(' .!')):
                        continue
                    name, qualitative = 'Оценка качества', True
            context = before + ' ' + after
            # Preserve modality in the existing name field; a planned or
            # conditional count is not evidence of completed work.
            if name in ('Наборы', 'Волонтёры', 'Специалисты'):
                # Preserve the action: a plan is not a completed result.
                if re.search(r'\b(?:план\w*|запланир\w*)', context):
                    if name == 'Наборы':
                        name = 'Наборы запланированы'
                elif not re.search(r'\bне\b', context):
                    if name == 'Наборы' and re.search(
                        r'\b(?:выдан\w*|выдали)\b', context,
                    ):
                        name = 'Наборы выданы'
                    elif name != 'Наборы' and re.search(
                        r'\b(?:обучен\w*|обучили)\b', context,
                    ):
                        name += ' обучены'
            if (name == 'Участники' and re.search(r'\bучастникам\b', after)
                    and re.search(r'\bвыдан\w*\b', clause)):
                name = 'Получатели наборов'
            # Keep dependent qualifiers and subsets out of the total key.
            if name == 'Участники':
                pattern = r'\bучастник\w*\s+([а-я-]+)'
                dependent = (re.search(pattern, before)
                             or re.search(pattern, after))
                if re.search(r'\b(?:в том числе|из них)\b', before):
                    name = 'Подгруппа: участники'
                elif dependent and dependent[1] not in (
                    'было', 'всего', 'стало', 'человек', 'чел',
                ) and dependent[1] not in WORDS:
                    name = f'Участники ({dependent[1]})'
            if name == 'Удовлетворённость':
                pattern = r'\bудовлетворенн\w*\s+([а-я-]+)'
                dependent = (re.search(pattern, before)
                             or re.search(pattern, after))
                if (dependent and not dependent[1].startswith('участник')
                        and dependent[1] not in WORDS
                        and not re.fullmatch(r'балл\w*', dependent[1])):
                    name = f'Удовлетворённость ({dependent[1]})'
            # A subset has its own identity, even when the head noun
            # is repeated. Appositive participant categories are not totals.
            if name is not None and (
                re.search(r'\b(?:из них|в том числе)\b', before)
                or (name == 'Участники' and re.search(
                    r'\bучастник\w*\s*[-—–]\s*[а-я-]+', after))
            ):
                if not name.startswith('Подгруппа:'):
                    name = f'Подгруппа: {name}'
            if modality and name not in ('Наборы', 'Наборы запланированы'):
                if name is not None:
                    name = f'Неутверждённый показатель: {name}'
            if label:
                consumed.add(label)
            standalone = not (clause[:match.start()].strip()
                              or clause[match.end():].strip(' .!'))
            # A clearly asserted count is still a measurement even if its
            # noun is unknown. Dates/times were removed earlier.
            nominal_count = bool(re.fullmatch(
                r'\s*(?:(?:число|количество)\s+[а-я-]+|'
                r'[а-я-]+(?:ов|ей|ых))\s*[:—–]?\s*', before
            ))
            subset_count = bool(re.match(r'\s*(?:из них|в том числе)\b',
                                         before))
            explicit_count = (nominal_count or subset_count or
                              (has_action
                               and bool(re.search(r'[а-я]', after))))
            if name is None and unit is None and not standalone:
                if not explicit_count:
                    continue
            try:
                value = float(parse_number(match.group()))
            except ValueError:
                continue
            if not math.isfinite(value):
                continue
            if qualitative or unit == 'балл':
                indicator_type = 'качественный'
            elif name is not None or unit is not None or explicit_count:
                indicator_type = 'количественный'
            else:
                indicator_type = None
            result.append({
                'name': name,
                'indicator_type': indicator_type,
                'value': value,
                'unit': unit,
            })
    return result
