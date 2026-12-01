"""Shared vocabulary for measurement heads and controlled count facts."""

from dataclasses import dataclass
from itertools import permutations

COUNT_COPULA = r"(?:составил[оаи]?|составляет|составляют|было|равно)"


@dataclass(frozen=True)
class CountMetric:
    """One countable object, its lexical stem and completed action."""

    key: str
    label: str
    noun: str
    action: str

    def record_form(self) -> str:
        """Recognize object names and explicit completed-action labels."""
        n, a = self.noun, self.action
        return rf'(?:(?:количество|число) )?{n}|{n} {a}|{a} {n}'

    def claim_form(self) -> str:
        """Generate ordinary word orders, without dropping qualifiers."""
        n, a = self.noun, self.action
        quantity = r'#(?: (?:шт\.?|штук(?:а|и)?))?'
        forms = [' '.join(parts) for parts in permutations((n, a, quantity))]
        forms.extend((' '.join(parts) for parts in permutations(
            (n, rf'было {a}', quantity))))
        forms.extend((
            rf'(?:количество|число) {n} (?:{COUNT_COPULA} )?{quantity}',
            rf'{n} (?:{COUNT_COPULA} )?{quantity}',
            rf'{quantity} {n}',
        ))
        return '|'.join(forms)


COUNTS = (
    CountMetric('consultations', 'Количество консультаций',
                r'консультаци(?:я|и|й|ю|ями|ям|ях)',
                r'(?:проведен[оыа]|провели)'),
    CountMetric('actions', 'Акции', r'акци(?:я|и|й|ю|ям|ями|ях)',
                r'(?:проведен[оыа]|провели)'),
    CountMetric('events', 'Мероприятия', r'мероприяти(?:е|я|й|ю|ям|ями|ях)',
                r'(?:проведен[оыа]|провели)'),
    CountMetric('preparations', 'Заготовки',
                r'заготов(?:ка|ки|ок|ку|кам|ками)',
                r'использован[оыа]'),
    CountMetric('photos', 'Фотоотчёты', r'фотоотчет(?:а|ов|ы|ам|ами)?',
                r'(?:подготовлен[оыа]|подготовили)'),
    CountMetric('workshops', 'Количество мастер-классов',
                r'мастер-класс(?:а|ов|ы|у|ам|ами|ах)?',
                r'(?:проведен[оыа]|провели)'),
    CountMetric('meetings', 'Встречи',
                r'встреч(?:а|и|у|ам|ами|ах)?',
                r'(?:проведен[оыа]|провели|состоял(?:ась|ись|ось))'),
    CountMetric('review_count', 'Отзывы', r'отзыв(?:ы|а|ов|ам|ами)?',
                r'(?:получен[оыа]|получили)'),
)

# Dependent event nouns are part of the participant entity, not event counts.
PARTICIPANTS_CONTEXT = (
    ('participants_action', 'Участники акции', r'участник\w* акции'),
    ('participants_seminar', 'Участники семинара', r'участник\w* семинара'),
    ('participants_event', 'Участники мероприятия',
     r'участник\w* мероприятия'),
    ('participants_meeting', 'Участники встречи', r'участник\w* встречи'),
    ('participants_workshop', 'Участники мастер-класса',
     r'участник\w* мастер-класса'),
    ('participants_project', 'Участники проекта', r'участник\w* проекта'),
)
