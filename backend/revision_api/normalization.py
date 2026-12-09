"""Canonical normalization and grading helpers for MCQ and True/False questions."""

import re
from django.core.exceptions import ValidationError


CANONICAL_TYPES = ('MCQ', 'TRUE_FALSE', 'SHORT_ANSWER')
CANONICAL_DIFFICULTIES = ('Easy', 'Medium', 'Hard')

_TYPE_ALIASES = {
    'mcq': 'MCQ',
    'multiple choice': 'MCQ',
    'multiple_choice': 'MCQ',
    'true/false': 'TRUE_FALSE',
    'true_false': 'TRUE_FALSE',
    'true / false': 'TRUE_FALSE',
    'tf': 'TRUE_FALSE',
    'short answer': 'SHORT_ANSWER',
    'short_answer': 'SHORT_ANSWER',
}

_TRUE_TOKENS = {'true', 't', 'a', '1', 'yes'}
_FALSE_TOKENS = {'false', 'f', 'b', '0', 'no'}
_MCQ_LETTER_RE = re.compile(r'^(?:option\s*)?[\(\[]?([A-Za-z])[\)\].:\s]?')


def normalize_question_type(raw_type):
    """Map variant question type labels to canonical MCQ / TRUE_FALSE / SHORT_ANSWER."""
    cleaned = re.sub(r'\s+', ' ', str(raw_type or 'MCQ').strip().lower())
    canonical = _TYPE_ALIASES.get(cleaned)
    if not canonical:
        raise ValidationError(f"Unsupported question_type: {raw_type!r}")
    return canonical


def normalize_difficulty(raw_difficulty):
    """Map difficulty strings to Easy, Medium, or Hard."""
    cleaned = str(raw_difficulty or 'Medium').strip().lower()
    if cleaned == 'easy':
        return 'Easy'
    if cleaned == 'hard':
        return 'Hard'
    if cleaned in ('medium', 'mixed', 'mixed levels', ''):
        return 'Medium'
    raise ValidationError(f"Unsupported difficulty: {raw_difficulty!r}")


def normalize_options(question_type, raw_options):
    """Convert dict or list-of-dicts options into canonical {'A': '...', ...} dict."""
    q_type = normalize_question_type(question_type)

    if q_type == 'TRUE_FALSE':
        return {'A': 'True', 'B': 'False'}

    if q_type == 'SHORT_ANSWER':
        return {} if not raw_options else (dict(raw_options) if isinstance(raw_options, dict) else {})

    normalized = {}
    if isinstance(raw_options, dict):
        items = raw_options.items()
    elif isinstance(raw_options, list):
        items = []
        for idx, entry in enumerate(raw_options):
            if not isinstance(entry, dict):
                continue
            letter = entry.get('letter') or entry.get('option_letter') or chr(65 + idx)
            text = entry.get('text') if 'text' in entry else entry.get('option_text', '')
            items.append((letter, text))
    else:
        items = []

    for key, val in items:
        letter = str(key or '').strip().upper()[:1]
        text = str(val or '').strip()
        if letter and text:
            normalized[letter] = text

    if len(normalized) < 2:
        raise ValidationError('MCQ questions require at least 2 non-empty options.')

    return dict(sorted(normalized.items()))


def _extract_correct_from_option_list(raw_options):
    if not isinstance(raw_options, list):
        return ''
    for idx, entry in enumerate(raw_options):
        if isinstance(entry, dict) and entry.get('is_correct'):
            return str(entry.get('letter') or entry.get('option_letter') or chr(65 + idx)).strip()
    return ''


def normalize_correct_answer(question_type, raw_answer, options_dict=None, raw_options=None):
    """Normalize correct answers across MCQ ('A'-'Z') and True/False ('True'/'False')."""
    q_type = normalize_question_type(question_type)
    answer_str = str(raw_answer or '').strip()

    if not answer_str and raw_options is not None:
        answer_str = _extract_correct_from_option_list(raw_options)

    if q_type == 'TRUE_FALSE':
        lowered = answer_str.lower()
        # Handle 'A. True' / 'B. False' as well as 'A' / 'B' / 'True' / 'False'
        if lowered.startswith('a.') or lowered.startswith('a)'):
            return 'True'
        if lowered.startswith('b.') or lowered.startswith('b)'):
            return 'False'
        if lowered in _TRUE_TOKENS:
            return 'True'
        if lowered in _FALSE_TOKENS:
            return 'False'
        raise ValidationError(f"Invalid True/False answer: {raw_answer!r}")

    if q_type == 'MCQ':
        if not answer_str:
            raise ValidationError('MCQ questions require a correct_answer.')

        opts = options_dict or {}
        # Check exact text match against option values first if answer_str is full option text
        for letter, opt_text in opts.items():
            if answer_str.casefold() == str(opt_text).strip().casefold():
                return letter

        match = _MCQ_LETTER_RE.match(answer_str)
        letter = match.group(1).upper() if match else ''
        if opts and letter not in opts:
            raise ValidationError(
                f"MCQ correct_answer {raw_answer!r} does not match available options {list(opts.keys())}."
            )
        if not letter:
            raise ValidationError(f"Invalid MCQ answer format: {raw_answer!r}")
        return letter

    if not answer_str:
        raise ValidationError('Short answer questions require a non-empty correct_answer.')
    return answer_str


def normalize_selected_answer(question_type, selected_answer, options_dict=None):
    """Normalize a student's submitted answer using the same canonical rules."""
    q_type = normalize_question_type(question_type)
    ans = str(selected_answer or '').strip()
    if not ans:
        return ''

    if q_type == 'TRUE_FALSE':
        lowered = ans.lower()
        if lowered.startswith('a.') or lowered.startswith('a)') or lowered in _TRUE_TOKENS:
            return 'True'
        if lowered.startswith('b.') or lowered.startswith('b)') or lowered in _FALSE_TOKENS:
            return 'False'
        return ans

    if q_type == 'MCQ':
        opts = options_dict or {}
        for letter, opt_text in opts.items():
            if ans.casefold() == str(opt_text).strip().casefold():
                return letter
        match = _MCQ_LETTER_RE.match(ans)
        return match.group(1).upper() if match else ans.upper()

    return re.sub(r'\s+', ' ', ans).strip().casefold()


def grade_answer(question_type, correct_answer, selected_answer, options_dict=None):
    """Grade a student's selected_answer against canonical correct_answer."""
    q_type = normalize_question_type(question_type)
    canonical_correct = normalize_correct_answer(q_type, correct_answer, options_dict=options_dict)
    normalized_selected = normalize_selected_answer(q_type, selected_answer, options_dict=options_dict)

    if not normalized_selected:
        return False

    if q_type == 'SHORT_ANSWER':
        canonical_text = re.sub(r'\s+', ' ', canonical_correct).strip().casefold()
        return normalized_selected == canonical_text

    return normalized_selected == canonical_correct
