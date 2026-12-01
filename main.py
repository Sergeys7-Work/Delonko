"""Run the three tasks and generate review tables."""

import json
from collections import Counter
from hashlib import sha256
from pathlib import Path

from indicators import detect_mismatches, extract_indicators, verify_claims

ROOT = Path(__file__).resolve().parent
# Manual numeric annotation of the exact supplied dataset, used only
# for reporting completeness. It is not input to any public function.
REFERENCE_SHA = ('53f286e1307866c5ea8b9f7736360f33c55fc54c917e25a9a8'
                 'c43f804af0585e')
REFERENCE_VALUES = {
    'R1': [5, 4], 'R2': [20, 12], 'R3': [10, 4.5], 'R4': [8, 35],
    'R5': [], 'R6': [7, 25, 3], 'R7': [14, 28], 'R8': [6],
}
APPROACH = [
    '\n## Подход и ограничения\n',
    'Извлечение: числа, единицы и названия определяются отдельными '
    'правилами. Отсутствующие поля — None; даты и время исключаются. '
    'План, необходимость, регистрация, заменённые значения и подгруппы '
    'не приравниваются к фактическому итогу в поддерживаемых конструкциях. '
    'Для исходных R1–R8 приведена ручная сверка чисел; она не используется '
    'алгоритмами. В R7 дети обобщены до участников.',
    'Сверка: полное смысловое совпадение, совместимые единицы и точное '
    'сравнение с относительным допуском 5% из catalog.json. Допуск '
    'позволяет учесть небольшое округление. При недостаточных основаниях '
    'или неподдерживаемой грамматике — unverifiable. Для составного '
    'утверждения требуется одна запись, подтверждающая все части. '
    'Сложные исправления, неравенства и дизъюнкции не поддерживаются. '
    'Предполагается общий согласованный контекст записей; '
    'универсальная семантическая корректность не гарантируется.',
    'Несоответствия: строгое превышение 30% относительно цели '
    '(Fraction на основе Decimal), диапазоны из catalog.json. '
    'При нулевой цели ненулевой факт считается отклонением, '
    'без деления на ноль. Проверки независимы. Отдельные коды для '
    'отсутствующего факта и неизвестной непустой единицы не предусмотрены '
    'ТЗ. Такие случаи требуют внешней валидации.',
]


def main() -> None:
    """Execute on the supplied fixtures and print/write the results."""
    source = (ROOT / 'dataset.json').read_bytes()
    data = json.loads(source)
    reference = (REFERENCE_VALUES
                 if sha256(source).hexdigest() == REFERENCE_SHA else {})
    parts = [
        '# Результаты\n', '## 1. Извлечение\n',
        '| ID | Извлечено | Пропуски / пояснение |', '|---|---|---|',
    ]
    for row in data['texts']:
        extracted = extract_indicators(row['text'])
        values = json.dumps(extracted, ensure_ascii=False)
        missing_name = sum(x['name'] is None for x in extracted)
        missing_value = sum(x['value'] is None for x in extracted)
        missing_unit = sum(x['unit'] is None for x in extracted)
        note = (f'Извлечено показателей: {len(extracted)}; '
                f'без названия: {missing_name}; '
                f'без значения: {missing_value}; '
                f'без единицы: {missing_unit}.')
        if row['id'] in reference:
            expected = Counter(reference[row['id']])
            found = Counter(x['value'] for x in extracted
                            if x['value'] is not None)
            note += (f' Ручная сверка чисел: совпало '
                     f'{sum((expected & found).values())}; '
                     f'пропущено {sum((expected - found).values())}; '
                     f'лишних {sum((found - expected).values())}.')
            if row['id'] == 'R7':
                note += ' Дети обобщены до участников.'
        parts.append(f"| {row['id']} | {values} | {note} |")
    parts.extend([
        '\n## 2. Утверждения\n',
        '| ID | Статус | Основание |', '|---|---|---|',
    ])
    for row in data['claims']:
        result = verify_claims([row['claim']], row['records'])[0]
        parts.append(
            f"| {row['id']} | {result['status']} | {result['evidence_id']} |"
        )
    parts.extend([
        '\n## 3. Несоответствия\n', '| ID | Проблемы |', '|---|---|',
    ])
    for row in data['indicators']:
        issues = detect_mismatches([row])
        details = '; '.join(
            f"{item['issue']}: {item['detail']}" for item in issues
        ) or 'Нет'
        parts.append(f"| {row['id']} | {details} |")
    parts.extend(APPROACH)
    text = '\n'.join(parts) + '\n'
    (ROOT / 'RESULTS.md').write_text(text, encoding='utf-8')
    print(text)


if __name__ == '__main__':
    main()
