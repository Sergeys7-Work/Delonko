"""Regression tests for the supplied fixtures and calculation boundaries."""

import json
from pathlib import Path

import pytest
from indicators import detect_mismatches, extract_indicators, verify_claims

ROOT = Path(__file__).resolve().parents[1]
DATA = json.loads((ROOT / 'dataset.json').read_text(encoding='utf-8'))


@pytest.mark.parametrize('text,value,unit', [
    ('5 чел.', 5, 'чел'), ('5 человек', 5, 'чел'), ('пять', 5, None),
    ('4.5/5', 4.5, None), ('35 кг', 35, 'кг'),
    ('качество 4,5 балла', 4.5, 'балл'),
])
def test_numeric_formats(text, value, unit):
    result = extract_indicators(text)
    assert len(result) == 1
    assert result[0]['value'] == value and result[0]['unit'] == unit


@pytest.mark.parametrize('row,values', zip(DATA['texts'], [
    [5, 4], [20, 12], [10, 4.5], [8, 35], [], [7, 25, 3], [14, 28], [6],
]))
def test_all_texts(row, values):
    assert [x['value'] for x in extract_indicators(row['text'])] == values


@pytest.mark.parametrize('row,expected', zip(DATA['claims'], [
    'confirmed', 'contradicted', 'confirmed', 'contradicted',
    'unverifiable', 'confirmed', 'confirmed', 'contradicted',
]))
def test_all_claims(row, expected):
    result = verify_claims([row['claim']], row['records'])[0]
    assert result['status'] == expected
    expected_id = (None if expected == 'unverifiable'
                   else row['records'][0]['id'])
    assert result['evidence_id'] == expected_id


@pytest.mark.parametrize('row,expected', zip(DATA['indicators'], [
    ['big_deviation'], ['big_deviation'], ['big_deviation'], [],
    ['no_target'], ['big_deviation', 'out_of_range'], ['no_unit'], [],
    ['big_deviation', 'out_of_range'], ['big_deviation'], ['no_unit'], [],
    ['big_deviation'], [], [],
]))
def test_all_indicators(row, expected):
    assert [x['issue'] for x in detect_mismatches([row])] == expected


def test_exact_threshold():
    row = {'id': 'x', 'value': 13, 'target_value': 10, 'unit': 'шт',
           'indicator_type': 'количественный'}
    assert detect_mismatches([row]) == []
    result = detect_mismatches([dict(row, value=13.1)])
    assert result[0]['issue'] == 'big_deviation'


def test_zero_target():
    row = {'id': 'x', 'value': 0, 'target_value': 0, 'unit': 'шт'}
    assert not detect_mismatches([row])
    assert detect_mismatches([dict(row, value=1)])[0]['issue'] == (
        'big_deviation'
    )


def test_qualitative_claim():
    result = verify_claims(['Благодарные отзывы родителей'], [])
    assert result[0]['status'] == 'unverifiable'


@pytest.mark.parametrize('row,expected', zip(DATA['texts'], [
    [('Участники', 'количественный', 5, 'чел'),
     ('Удовлетворённость', 'качественный', 4, 'балл')],
    [('Наборы выданы', 'количественный', 20, 'набор'),
     ('Участники', 'количественный', 12, 'чел')],
    [('Специалисты обучены', 'количественный', 10, None),
     ('Оценка качества', 'качественный', 4.5, None)],
    [('Участники', 'количественный', 8, None),
     ('Вторсырьё', 'количественный', 35, 'кг')],
    [],
    [('Количество консультаций', 'количественный', 7, None),
     ('Наборы выданы', 'количественный', 25, 'шт'),
     ('Оценка качества', 'качественный', 3, 'балл')],
    [('Участники', 'количественный', 14, None),
     ('Заготовки', 'количественный', 28, 'шт')],
    [('Участники', 'количественный', 6, None)],
]))
def test_full_extraction(row, expected):
    actual = [(x['name'], x['indicator_type'], x['value'], x['unit'])
              for x in extract_indicators(row['text'])]
    assert actual == expected
