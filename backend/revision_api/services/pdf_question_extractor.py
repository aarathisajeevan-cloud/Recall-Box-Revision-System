"""PDF Question Bank extractor (Case B) ported from module_sources/revision_latest/revision/pdf_question_extractor.py."""

import re
import pdfplumber
import pymupdf


def extract_pdf_text(pdf_path):
    try:
        extracted_text = ""

        document = pymupdf.open(pdf_path)
        try:
            for page_number, page in enumerate(document, start=1):
                page_text = page.get_text("text", sort=True)
                extracted_text += f"\n\n--- Page {page_number} ---\n"
                extracted_text += page_text
        finally:
            document.close()

        # Fallback: pdfplumber
        if len(extracted_text.strip()) < 30:
            extracted_text = ""
            with pdfplumber.open(pdf_path) as pdf:
                for page_number, page in enumerate(pdf.pages, start=1):
                    page_text = page.extract_text() or ""
                    extracted_text += f"\n\n--- Page {page_number} ---\n"
                    extracted_text += page_text

        if not extracted_text.strip():
            return {
                "success": False,
                "error": "No readable text found in this PDF.",
            }

        return {
            "success": True,
            "text": extracted_text,
        }

    except Exception as error:
        return {
            "success": False,
            "error": str(error),
        }


def clean_text(text):
    text = text.replace("\xa0", " ")
    text = text.replace("\uf0b7", " ")
    text = re.sub(r'(?im)^\s*---\s*Page\s+\d+\s*---\s*$', '', text)
    text = re.sub(r'[ \t]+', ' ', text)
    text = re.sub(r'\n{3,}', '\n\n', text)
    return text.strip()


def extract_answer_key(text):
    answer_key = {}

    patterns = [
        r'(?im)^\s*(\d{1,3})\s*[-.):]\s*[\(\[]?([A-D])[\)\]]?\s*$',
        r'(?im)^\s*(?:Q(?:uestion)?\.?\s*)?(\d{1,3})\s*[:\-.)]\s*[\(\[]?([A-D])[\)\]]?\s*$',
    ]

    for pattern in patterns:
        matches = re.findall(pattern, text)
        for number, answer in matches:
            answer_key[int(number)] = answer.upper()

    key_section_match = re.search(
        r'(?is)(?:^|\n)\s*(?:answer\s*key|answers)\s*[:\-]?\s*\n(.*)',
        text,
    )
    if key_section_match:
        key_section = key_section_match.group(1)
        inline_matches = re.findall(
            r'(?i)(?:Q(?:uestion)?\.?\s*)?(\d{1,3})\s*[-.):]\s*[\(\[]?([A-D])[\)\]]?(?=\s|,|;|$)',
            key_section,
        )
        for number, answer in inline_matches:
            answer_key.setdefault(int(number), answer.upper())

    return answer_key


def split_question_blocks(text):
    text = re.split(
        r'(?im)(?:^|\n)\s*(?:answer\s*key|answers)\s*[:\-]?\s*(?:\n|$)',
        text,
    )[0]

    pattern = re.compile(
        r'(?im)^[ \t]*(?:question\s*|q\.?[ \t]*)?(\d{1,3})[.)\:][ \t]+'
    )

    matches = list(pattern.finditer(text))
    blocks = []

    for index, match in enumerate(matches):
        start = match.end()
        end = matches[index + 1].start() if index + 1 < len(matches) else len(text)
        number = int(match.group(1))
        block = text[start:end].strip()
        if block:
            blocks.append((number, block))

    return blocks


def extract_options(block):
    option_pattern = re.compile(
        r'(?im)^[ \t]*(?:\(([A-D])\)|([A-D])[.)])[ \t]+'
    )
    matches = list(option_pattern.finditer(block))

    if len(matches) < 2:
        option_pattern = re.compile(
            r'(?i)(?:^|\s)(?:\(([A-D])\)|([A-D])[.)])\s+'
        )
        matches = list(option_pattern.finditer(block))

    if len(matches) < 2:
        return "", {}

    question_text = block[:matches[0].start()].strip()
    options = {}

    for index, match in enumerate(matches):
        letter = (match.group(1) or match.group(2)).upper()
        start = match.end()
        end = matches[index + 1].start() if index + 1 < len(matches) else len(block)
        option_text = block[start:end].strip()

        option_text = re.split(
            r'(?im)^\s*(?:answer|correct\s+answer|correct\s+option|ans|explanation|solution|reason|detailed\s+explanation)\s*[:\-]',
            option_text,
        )[0]

        options[letter] = clean_text(option_text)

    return clean_text(question_text), options


def extract_correct_answer(block):
    pattern = re.compile(
        r'(?im)^\s*(?:correct\s+answer|correct\s+option|answer|ans)'
        r'\s*[:\-]\s*(?:option\s*)?[\(\[]?([A-D])[\)\]]?(?:[.)\s]|$)'
    )
    match = pattern.search(block)
    if match:
        return match.group(1).upper()
    return ""


def extract_explanation(block):
    pattern = re.compile(
        r'(?is)(?:explanation|solution|reason|detailed explanation)\s*[:\-]\s*(.*)'
    )
    match = pattern.search(block)
    if match:
        explanation = match.group(1).strip()
        explanation = re.split(
            r'(?im)^\s*(?:question|section)\s+\d+',
            explanation,
        )[0]
        return clean_text(explanation)

    answer_pattern = re.compile(
        r'(?im)^\s*(?:correct\s+answer|answer|ans)\s*[:\-]\s*(.*)'
    )
    match = answer_pattern.search(block)
    if match:
        answer_text = match.group(1).strip()
        answer_text = re.sub(
            r'^(?:option\s*)?[\(\[]?[A-D][\)\].]?\s*',
            '',
            answer_text,
            flags=re.IGNORECASE,
        )
        separator = re.search(r'[—–−]|(?<!\w)\s-\s', answer_text)
        if separator:
            return clean_text(answer_text[separator.end():])

    return ""


def parse_questions(extracted_text):
    questions = []
    text = clean_text(extracted_text)
    answer_key = extract_answer_key(text)
    blocks = split_question_blocks(text)
    seen_questions = set()

    for number, block in blocks:
        question_text, options = extract_options(block)
        if len(options) < 2:
            continue

        correct_answer = extract_correct_answer(block)
        if not correct_answer:
            correct_answer = answer_key.get(number, "")

        explanation = extract_explanation(block)
        options = {key: value for key, value in options.items() if value.strip()}
        if len(options) < 2 or not question_text:
            continue

        normalized = re.sub(r'\W+', '', question_text.lower())
        if normalized in seen_questions:
            continue
        seen_questions.add(normalized)

        needs_review = not correct_answer or correct_answer not in options

        questions.append({
            "question_number": number,
            "question_text": question_text,
            "question_type": "MCQ",
            "options": options,
            "options_json": options,
            "correct_answer": correct_answer,
            "explanation": explanation,
            "needs_review": needs_review,
        })

    return questions
