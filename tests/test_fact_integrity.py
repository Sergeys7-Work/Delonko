"""Check both sides of factual contrasts without mutating evidence."""

import pytest

from indicators import extract_indicators, verify_claims


@pytest.mark.parametrize('text,metric,expected,other', [
    ('Нужно провести 5 консультаций; проведено 2 консультации',
     'консультаций', 2, 5),
    ('Приглашено 12 участников; пришло 8 участников',
     'участников', 8, 12),
    ('Зарегистрировано 12 участников; пришло 8 участников',
     'участников', 8, 12),
    ('Вместо 5 консультаций проведено 2 консультации',
     'консультаций', 2, 5),
    ('Проведено 8 консультаций, из них 3 выездные консультации',
     'консультаций', 8, 3),
    ('Всего участников 12, 4 участника — дети',
     'участников', 12, 4),
    ('Требуется 20 встреч; проведено 9 встреч',
     'встреч', 9, 20),
    ('Проведено 18 встреч, в том числе 7 встреч',
     'встреч', 18, 7),
])
def test_fact_and_other_quantity(text, metric, expected, other):
    """The actual total is supported, the other quantity is not."""
    records = [dict(row, id=str(i)) for i, row in enumerate(
        extract_indicators(text)
    )]
    assert sorted(row['value'] for row in records) == sorted(
        [expected, other]
    )
    claims = [f'Количество {metric} составило {n}'
              for n in (expected, other)]
    results = verify_claims(claims, records)
    assert results[0]['status'] == 'confirmed'
    assert results[1]['status'] != 'confirmed'


def test_unit_in_label():
    """An explicitly specified measurement unit is not missing."""
    row, = extract_indicators('Вторсырьё (кг): 35')
    assert (row['name'], row['value'], row['unit']) == (
        'Вторсырьё', 35, 'кг'
    )


def test_literal_count_requires_compatible_unit():
    """The count of people cannot be evidenced by a mass."""
    claim = 'Количество детей составило 7'
    row = {'id': 'r', 'name': 'Количество детей', 'value': 7}
    for unit, expected in [('чел', 'confirmed'), ('кг', 'unverifiable')]:
        result, = verify_claims([claim], [dict(row, unit=unit)])
        assert result['status'] == expected
