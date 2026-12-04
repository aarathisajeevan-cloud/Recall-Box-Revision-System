"""Generate source-grounded questions with deterministic, offline rules.

This module deliberately uses no model, API, or network connection. It turns
explicit definitions in extracted PDF text into recall questions and factual
sentences into true/false questions. Questions are only emitted when a source
sentence can be attached as evidence.
"""

import re


QUESTION_TYPES = ("MCQ", "True/False")
DIFFICULTIES = ("Easy", "Medium", "Hard")
GENERATOR_NAME = "Offline rule-based generator"

_PAGE_MARKER = re.compile(r"^---\s*Page\s+(\d+)\s*---$", re.IGNORECASE)
_DEFINITION_RE = re.compile(
    r"^(?P<term>[A-Za-z][A-Za-z0-9()/'’ -]{1,69}?)\s+"
    r"(?P<relation>is defined as|are defined as|refers to|means|is|are|"
    r"consists of|includes|contains|comprises)\s+"
    r"(?P<definition>[^.!?;\n]{8,220})[.!?]?$",
    re.IGNORECASE,
)
_SAFE_FALSE_RELATIONS = {
    "is defined as": "is not defined as",
    "are defined as": "are not defined as",
    "refers to": "does not refer to",
    "means": "does not mean",
    "is": "is not",
    "are": "are not",
}
_WORD_RE = re.compile(r"[A-Za-z0-9]+(?:['’][A-Za-z0-9]+)?")
_BAD_SUBJECTS = {
    "there", "this", "that", "these", "those", "it", "they", "we", "you",
    "he", "she", "i", "which", "who", "what", "when", "where", "how",
}


def get_ai_backend_status():
    """Keep the old status API for callers while reporting the local backend."""
    return {
        "configured": True,
        "provider": "Local deterministic rules",
        "model": GENERATOR_NAME,
        "message": "Ready — question generation runs offline.",
    }


def get_openai_api_key():
    """Deprecated compatibility shim; local generation does not use API keys."""
    return ""


def get_openai_model():
    """Deprecated compatibility shim; return the active local generator name."""
    return GENERATOR_NAME


def save_openai_config(api_key="", model=""):
    """Deprecated compatibility shim; there is no remote configuration to save."""
    return True


def test_openai_api_key(api_key="", model=""):
    """Deprecated compatibility shim for older settings screens."""
    return True, "Question generation is local and does not require an API key."


def clean_document_text(text):
    text = (text or "").replace("\x00", " ").replace("\r", "\n")
    text = re.sub(r"[\t\f\v ]+", " ", text)
    text = re.sub(r" *\n *", "\n", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()


def _source_pages(text):
    """Return readable source lines grouped by their PDF page marker."""
    pages = []
    page_number = 1
    lines = []
    for line in clean_document_text(text).splitlines():
        match = _PAGE_MARKER.fullmatch(line.strip())
        if match:
            if lines:
                pages.append((page_number, "\n".join(lines).strip()))
            page_number = int(match.group(1))
            lines = []
        else:
            lines.append(line)
    if lines:
        pages.append((page_number, "\n".join(lines).strip()))
    return pages or [(1, clean_document_text(text))]


def chunk_document(text, max_chars=12000, overlap=700):
    """Compatibility helper that preserves page metadata while splitting text."""
    del overlap  # Rule-based generation works sentence-by-sentence; overlap is unnecessary.
    chunks = []
    for page, page_text in _source_pages(text):
        if not page_text:
            continue
        for start in range(0, len(page_text), max(1, max_chars)):
            part = page_text[start:start + max_chars].strip()
            if part:
                chunks.append({"text": part, "start_page": page, "end_page": page})
    return chunks


def _sentences(page_text):
    """Split extracted text conservatively and discard headers/short fragments."""
    for paragraph in re.split(r"\n\s*\n", page_text):
        # PDF extraction commonly inserts a newline at every visual line end.
        paragraph = re.sub(r"(?<!\n)\n(?!\n)", " ", paragraph)
        paragraph = re.sub(r"\s+", " ", paragraph).strip(" \t-•")
        if not paragraph:
            continue
        # A sentence boundary is accepted only before a likely new sentence,
        # which avoids most decimal and abbreviation splits in extracted text.
        pieces = re.split(r"(?<=[.!?])\s+(?=(?:[A-Z0-9(\"']))", paragraph)
        for piece in pieces:
            sentence = piece.strip(" \t-•")
            words = _WORD_RE.findall(sentence)
            if 6 <= len(words) <= 55 and len(sentence) >= 35:
                yield sentence


def _extract_definitions(sentences):
    definitions = []
    seen = set()
    for page, sentence in sentences:
        normalized = re.sub(r"\s+", " ", sentence).strip()
        match = _DEFINITION_RE.match(normalized)
        if not match:
            continue
        term = match.group("term").strip(" ,:-")
        relation = re.sub(r"\s+", " ", match.group("relation").lower())
        definition = match.group("definition").strip(" ,:-")
        term_words = _WORD_RE.findall(term)
        if (not term_words or len(term_words) > 9
                or term_words[0].lower() in _BAD_SUBJECTS
                or len(_WORD_RE.findall(definition)) < 3):
            continue
        key = (term.casefold(), definition.casefold())
        if key in seen:
            continue
        seen.add(key)
        definitions.append({
            "term": term,
            "relation": relation,
            "definition": definition,
            "sentence": normalized,
            "page": page,
        })
    return definitions


def _options_for_definition(definition, definitions):
    """Use other explicit definitions from this PDF as distractors."""
    distractors = []
    for other in definitions:
        candidate = other["definition"]
        if (other is definition or candidate.casefold() == definition["definition"].casefold()
                or len(candidate) > 180):
            continue
        if candidate.casefold() not in {item.casefold() for item in distractors}:
            distractors.append(candidate)
        if len(distractors) == 3:
            break
    if len(distractors) != 3:
        return None

    # Rotate the correct choice so it is not always option A. The ordering is
    # deterministic for a given PDF and does not rely on random state.
    options = distractors[:]
    correct_index = definitions.index(definition) % 4
    options.insert(correct_index, definition["definition"])
    return options, correct_index


def _mcq(definition, definitions, subject, topic, difficulty):
    option_data = _options_for_definition(definition, definitions)
    if not option_data:
        return None
    options, correct_index = option_data
    return {
        "question_text": f"According to the document, what is {definition['term']}?",
        "question_type": "MCQ",
        "difficulty": difficulty,
        "options": [
            {"letter": chr(65 + index), "text": value, "is_correct": index == correct_index}
            for index, value in enumerate(options)
        ],
        "answer": chr(65 + correct_index),
        "correct_answer": chr(65 + correct_index),
        "explanation": f"Source (page {definition['page']}): {definition['sentence']}",
        "source_page": definition["page"],
        "subject": subject,
        "topic": topic,
        "marks": {"Easy": 1.0, "Medium": 2.0, "Hard": 3.0}[difficulty],
    }


def _true_false(definition, subject, topic, difficulty, make_false=False):
    relation = definition["relation"]
    if make_false:
        replacement = _SAFE_FALSE_RELATIONS.get(relation)
        if not replacement:
            return None
        claim = re.sub(
            rf"\b{re.escape(relation)}\b",
            replacement,
            definition["sentence"],
            count=1,
            flags=re.IGNORECASE,
        )
        answer = "False"
    else:
        claim = definition["sentence"]
        answer = "True"
    return {
        "question_text": f"True or False: {claim}",
        "question_type": "True/False",
        "difficulty": difficulty,
        "options": [
            {"letter": "A", "text": "True", "is_correct": answer == "True"},
            {"letter": "B", "text": "False", "is_correct": answer == "False"},
        ],
        "answer": answer,
        "correct_answer": answer,
        "explanation": f"Source (page {definition['page']}): {definition['sentence']}",
        "source_page": definition["page"],
        "subject": subject,
        "topic": topic,
        "marks": {"Easy": 1.0, "Medium": 2.0, "Hard": 3.0}[difficulty],
    }


def _fallback_true_false(sentence, page, subject, topic, difficulty):
    """Make a directly quoted true/false item when no definition was found."""
    return {
        "question_text": f"True or False: {sentence}",
        "question_type": "True/False",
        "difficulty": difficulty,
        "options": [
            {"letter": "A", "text": "True", "is_correct": True},
            {"letter": "B", "text": "False", "is_correct": False},
        ],
        "answer": "True",
        "correct_answer": "True",
        "explanation": f"Source (page {page}): {sentence}",
        "source_page": page,
        "subject": subject,
        "topic": topic,
        "marks": {"Easy": 1.0, "Medium": 2.0, "Hard": 3.0}[difficulty],
    }


def generate_questions_from_text(text, count=5, question_types=None, difficulty="Medium",
                                 subject="General", topic="General", source_page=None):
    """Generate factual questions locally, using only explicit PDF statements."""
    cleaned = clean_document_text(text)
    if len(cleaned) < 40:
        return {
            "success": False,
            "questions": [],
            "source": GENERATOR_NAME,
            "message": "The document has too little readable text to generate questions.",
        }
    try:
        requested_count = max(1, min(int(count), 100))
    except (TypeError, ValueError):
        requested_count = 5
    allowed = [item for item in (question_types or ["MCQ"]) if item in QUESTION_TYPES]
    if not allowed:
        return {"success": False, "questions": [], "source": GENERATOR_NAME,
                "message": "Select at least one supported question type."}
    if difficulty == "Mixed Levels":
        difficulty = "Mixed"
    if difficulty not in (*DIFFICULTIES, "Mixed"):
        difficulty = "Medium"

    sentence_records = [
        (page, sentence)
        for page, page_text in _source_pages(cleaned)
        for sentence in _sentences(page_text)
    ]
    definitions = _extract_definitions(sentence_records)
    generated = []
    seen = set()
    try:
        forced_page = max(1, int(source_page)) if source_page else None
    except (TypeError, ValueError):
        forced_page = None

    def add(question):
        key = re.sub(r"[^a-z0-9]", "", question["question_text"].lower())
        if key in seen or len(generated) >= requested_count:
            return
        seen.add(key)
        if forced_page:
            question["source_page"] = forced_page
            # Retain the evidence quote while making the selected source page explicit.
            question["explanation"] = re.sub(r"^Source \(page \d+\):", f"Source (page {forced_page}):", question["explanation"])
        generated.append(question)

    for index, definition in enumerate(definitions):
        level = DIFFICULTIES[index % len(DIFFICULTIES)] if difficulty == "Mixed" else difficulty
        if "MCQ" in allowed:
            question = _mcq(definition, definitions, subject, topic, level)
            if question:
                add(question)
        if "True/False" in allowed and len(generated) < requested_count:
            # A controlled negation is safe only for explicit, non-negated
            # definition statements; the source sentence remains the evidence.
            if not re.search(r"\b(not|never|no longer|cannot|can't)\b", definition["sentence"], re.I):
                add(_true_false(definition, subject, topic, level))
                if len(generated) < requested_count:
                    false_question = _true_false(definition, subject, topic, level, make_false=True)
                    if false_question:
                        add(false_question)
        if len(generated) >= requested_count:
            break

    if "True/False" in allowed and len(generated) < requested_count:
        for index, (page, sentence) in enumerate(sentence_records):
            level = DIFFICULTIES[index % len(DIFFICULTIES)] if difficulty == "Mixed" else difficulty
            add(_fallback_true_false(sentence, page, subject, topic, level))
            if len(generated) >= requested_count:
                break

    if not generated:
        if "MCQ" in allowed and not definitions:
            message = (
                "No clear definition patterns were found for MCQs. Try a PDF with explicit definitions, "
                "or select True/False questions."
            )
        elif "MCQ" in allowed and len(definitions) < 4:
            message = (
                "The PDF has too few distinct definitions for safe four-option MCQs. "
                "Select True/False or use a document with more defined terms."
            )
        else:
            message = "No suitable source sentences were found. Check that the PDF text was extracted correctly."
        return {"success": False, "questions": [], "source": GENERATOR_NAME, "message": message}

    message = f"Generated {len(generated)} question(s) offline from statements found in the document."
    if len(generated) < requested_count:
        message += " Fewer questions were available than requested; no unsupported questions were added."
    return {"success": True, "questions": generated, "source": GENERATOR_NAME, "message": message}
