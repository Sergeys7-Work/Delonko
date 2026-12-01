"""Deterministic extraction, evidence matching and indicator validation."""

import json
from decimal import Decimal
from fractions import Fraction
from pathlib import Path
from typing import Any

from fact_rules import compatible, numeric, parse_claim, valid_value
from text_rules import extract_measurements

CATALOG = json.loads(
    Path(__file__).with_name('catalog.json').read_text(encoding='utf-8')
)


def extract_indicators(text: str) -> list[dict[str, Any]]:
    """Extract explicit measurements without inventing missing fields."""
    rating_max = CATALOG['indicator_types']['качественный']['max']
    return extract_measurements(text, CATALOG['units'], rating_max)


def verify_claims(
    claims: list[str], records: list[dict[str, Any]]
) -> list[dict[str, Any]]:
    """Compare only fully parsed facts with semantically matching records."""
    results = []
    tolerance = Decimal(str(CATALOG['claim_tolerance']))
    rating_max = CATALOG['indicator_types']['качественный']['max']
    for claim in claims:
        status, evidence = 'unverifiable', None
        facts = parse_claim(claim, rating_max)
        if facts:
            matches = []
            for fact in facts:
                comparable = [(i, r) for i, r in enumerate(records)
                              if compatible(fact, r, CATALOG)]
                confirmed = []
                for index, record in comparable:
                    value = numeric(record['value'])
                    if (value is not None
                            and valid_value(fact.key, fact.value, CATALOG)
                            and abs(Fraction(fact.value) - Fraction(value))
                            <= abs(Fraction(value)) * Fraction(tolerance)):
                        confirmed.append(index)
                if comparable and not confirmed:
                    status = 'contradicted'
                    evidence = min((r['id'] for _, r in comparable), key=str)
                    break
                matches.append(set(confirmed))
            else:
                # The public contract allows one evidence ID only.
                common = set.intersection(*matches) if matches else set()
                if common:
                    status = 'confirmed'
                    evidence = min((records[i]['id'] for i in common), key=str)
        results.append({
            'claim': claim, 'status': status, 'evidence_id': evidence,
        })
    return results


def detect_mismatches(
    indicators: list[dict[str, Any]]
) -> list[dict[str, Any]]:
    """Emit each independently detected indicator issue."""
    results = []
    threshold = Decimal(str(CATALOG['deviation_threshold']))
    for indicator in indicators:
        def add(issue: str, detail: str) -> None:
            """Append an issue for the current indicator."""
            results.append({
                'id': indicator.get('id'), 'issue': issue, 'detail': detail,
            })

        value = indicator.get('value')
        target = indicator.get('target_value')
        v, t = numeric(value), numeric(target)
        if value is not None and v is None:
            raise ValueError('value must be a finite real number')
        if target is not None and t is None:
            raise ValueError('target_value must be a finite real number')
        if target is None:
            add('no_target', 'Целевое значение отсутствует')
        elif v is not None and t is not None:
            if t == 0:
                if v != 0:
                    add('big_deviation',
                        'Ненулевой факт при нулевой цели; '
                        'относительное отклонение не определено')
            else:
                deviation = abs(v - t) / abs(t)
                exact_delta = abs(Fraction(v) - Fraction(t))
                if exact_delta > abs(Fraction(t)) * Fraction(threshold):
                    add('big_deviation',
                        f'Отклонение {deviation:.2%} (округлено); '
                        f'точное значение превышает порог '
                        f'{threshold.normalize():%}')
        if not str(indicator.get('unit') or '').strip():
            add('no_unit', 'Единица измерения отсутствует')
        bounds = CATALOG['indicator_types'].get(
            indicator.get('indicator_type'), {}
        )
        if v is not None and bounds:
            minimum, maximum = bounds['min'], bounds['max']
            if ((minimum is not None and v < Decimal(str(minimum)))
                    or (maximum is not None and v > Decimal(str(maximum)))):
                add('out_of_range',
                    f'Значение {value} вне диапазона {minimum}–{maximum}')
    return results
