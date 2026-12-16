
import re
from dataclasses import dataclass
from typing import Optional


@dataclass
class ParsedSection:
    section_number: str
    node_type: str
    title: Optional[str]
    full_text: str
    parent_number: Optional[str] = None
    page_start: Optional[int] = None
    page_end: Optional[int] = None
    display_order: int = 0

def normalize_section_heading(line: str) -> str:
    line = line.strip()

    # Remove amendment footnote markers attached to section numbers.
    line = re.sub(
        r"^\d+\[(?=\d+[A-Z]?\.)",
        "",
        line,
        count=1,
    )

    # Correct the PDF extraction artifact: 266A. -> 66A.
    if re.match(r"^266A\.", line):
        line = line[1:]

    return line

SECTION_PATTERN = re.compile(
    r"^(?:Section\s+)?(?P<number>\d+[A-Z]?)\.\s*(?P<heading>.+?)\s*$",
    re.IGNORECASE,
)

RULE_PATTERN = re.compile(
    r"^(?:Rule\s+)?(?P<number>\d+[A-Z]?)\.\s*(?P<heading>.+?)\s*$",
    re.IGNORECASE,
)
DATE_PREFIX_PATTERN = re.compile(
    r"^\d{1,2}\.\d{1,2}\.\d{4}\b"
)


SUBSECTION_PATTERN = re.compile(
    r"^\((?P<number>\d+[A-Za-z]?)\)(?!\s*of\b)\s*(?P<text>.*)$",
    re.IGNORECASE,
)

CHAPTER_PATTERN = re.compile(
    r"^(?P<kind>CHAPTER|PART)\s+"
    r"(?P<number>[IVXLCDM]+|\d+)"
    r"(?:\s+[-–—]?\s*(?P<title>.+))?$",
    re.IGNORECASE,
)


SCHEDULE_PATTERN = re.compile(
    r"^(?:(?:FIRST|SECOND|THIRD|FOURTH|FIFTH|SIXTH|SEVENTH|"
    r"EIGHTH|NINTH|TENTH|ELEVENTH|TWELFTH|THIRTEENTH|"
    r"FOURTEENTH|FIFTEENTH|SIXTEENTH)\s+)?SCHEDULE\s*$",
    re.IGNORECASE,
)

FOOTNOTE_START_PATTERN = re.compile(
    r"^\d+\.\s*(?:"
    r"Subs\.|"
    r"Ins\.|"
    r"Omitted\b|"
    r"The word(?:s)?\b|"
    r"Clause(?:s)?\b|"
    r"Sub-section(?:s)?\b|"
    r"Section(?:s)?\b|"
    r"\d{1,2}(?:st|nd|rd|th)\b"
    r")",
    re.IGNORECASE,
)


DEVANAGARI_PATTERN = re.compile(r"[\u0900-\u097F]")
LATIN_PATTERN = re.compile(r"[A-Za-z]")


def clean_text(text: str) -> str:
    text = text.replace("\x00", "").replace("\u00a0", " ")
    text = re.sub(r"[ \t]+", " ", text)
    return text.strip()


def is_primarily_english(text: str) -> bool:
    devanagari_count = len(DEVANAGARI_PATTERN.findall(text))
    latin_count = len(LATIN_PATTERN.findall(text))

    if devanagari_count == 0:
        return True

    return latin_count >= devanagari_count



def _parse_lines(
    lines: list[tuple[Optional[int], str]],
    document_type: str,
    language: str,
) -> list[ParsedSection]:

    results: list[ParsedSection] = []

    current_number = None
    current_title = None
    current_node_type = None

    parent_lines: list[str] = []
    parent_pages: list[int] = []

    subsection_number = None
    subsection_lines: list[str] = []
    subsection_pages: list[int] = []

    inside_schedules = False
    ignoring_page_tail = False
    previous_page_number = None

    def add_page(pages: list[int], page_number: Optional[int]):
        if page_number is not None and (
            not pages or pages[-1] != page_number
        ):
            pages.append(page_number)

    def flush_subsection():
        nonlocal subsection_number
        nonlocal subsection_lines, subsection_pages

        if subsection_number is None or current_number is None:
            return

        content = clean_text("\n".join(subsection_lines))

        if content:
            results.append(
                ParsedSection(
                    section_number=f"{current_number}({subsection_number})",
                    node_type="subsection",
                    title=None,
                    full_text=content,
                    parent_number=current_number,
                    page_start=min(subsection_pages) if subsection_pages else None,
                    page_end=max(subsection_pages) if subsection_pages else None,
                    display_order=len(results),
                )
            )

        subsection_number = None
        subsection_lines = []
        subsection_pages = []

    def parent_insertion_index() -> int:
        for index, item in enumerate(results):
            if item.parent_number == current_number:
                return index
        return len(results)

    def flush_parent():
        nonlocal current_number, current_title, current_node_type
        nonlocal parent_lines, parent_pages

        if current_number is None:
            return

        flush_subsection()

        content = clean_text("\n".join(parent_lines))

        if content:
            parent = ParsedSection(
                section_number=current_number,
                node_type=current_node_type,
                title=current_title,
                full_text=content,
                page_start=min(parent_pages) if parent_pages else None,
                page_end=max(parent_pages) if parent_pages else None,
                display_order=0,
            )

            results.insert(parent_insertion_index(), parent)

        current_number = None
        current_title = None
        current_node_type = None
        parent_lines = []
        parent_pages = []

    heading_pattern = (
        RULE_PATTERN if document_type == "rules" else SECTION_PATTERN
    )

    for page_number, raw_line in lines:
        if page_number != previous_page_number:
            ignoring_page_tail = False
            previous_page_number = page_number

        line = clean_text(raw_line)

        if not line:
            if current_number is not None and not ignoring_page_tail:
                parent_lines.append("")
                if subsection_number is not None:
                    subsection_lines.append("")
            continue

        if ignoring_page_tail:
            continue

        if re.fullmatch(r"\d{1,3}", line):
            continue

        if line == "IndiaCode":
            continue

        line = normalize_section_heading(line)

        if document_type == "rules" and DATE_PREFIX_PATTERN.match(line):
            continue


        if language == "en" and not is_primarily_english(line):
            continue

        if SCHEDULE_PATTERN.match(line):
            flush_parent()
            inside_schedules = True
            continue

        if inside_schedules:
            continue

        chapter_match = CHAPTER_PATTERN.match(line)

        if chapter_match:
            flush_parent()

            kind = chapter_match.group("kind").upper()
            node_type = "part" if kind == "PART" else "chapter"

            results.append(
                ParsedSection(
                    section_number=chapter_match.group("number"),
                    node_type=node_type,
                    title=clean_text(chapter_match.group("title") or "") or None,
                    full_text=line,
                    page_start=page_number,
                    page_end=page_number,
                    display_order=len(results),
                )
            )
            continue

        heading_match = heading_pattern.match(line)

        is_next_heading = False
        if heading_match and current_number is not None:
            current_match = re.match(r"\d+", str(current_number))
            candidate_match = re.match(
                r"\d+", heading_match.group("number")
            )

            if current_match and candidate_match:
                is_next_heading = (
                    int(candidate_match.group())
                    > int(current_match.group())
                )

        if FOOTNOTE_START_PATTERN.match(line) and not is_next_heading:
            ignoring_page_tail = True
            continue

        # Process section/rule heading and detect inline subsection.
        if heading_match:
            flush_parent()

            current_number = heading_match.group("number")
            heading_text = clean_text(heading_match.group("heading"))

            current_node_type = (
                "rule" if document_type == "rules" else "section"
            )

            inline_subsection = re.search(
                r"\((?P<number>\d+[A-Za-z]?)\)\s*(?P<text>.+)$",
                heading_text,
            )

            if (
                inline_subsection
                and heading_text[:inline_subsection.start()].rstrip().endswith(
                    ("–", "—", "-")
                )
            ):
                current_title = heading_text[
                    :inline_subsection.start()
                ].rstrip(" .–—-")

                subsection_number = inline_subsection.group("number")

                subsection_text = (
                    f"({subsection_number}) "
                    f"{inline_subsection.group('text')}"
                )

                subsection_lines = [subsection_text]
                subsection_pages = []
                add_page(subsection_pages, page_number)

            else:
                current_title = heading_text or None

            parent_lines = [line]
            parent_pages = []
            add_page(parent_pages, page_number)
            continue

        subsection_match = SUBSECTION_PATTERN.match(line)

        if current_number is not None and subsection_match:
            flush_subsection()

            subsection_number = subsection_match.group("number")
            subsection_lines = [line]
            subsection_pages = []
            add_page(subsection_pages, page_number)

            parent_lines.append(line)
            add_page(parent_pages, page_number)
            continue

        if current_number is not None:
            parent_lines.append(line)
            add_page(parent_pages, page_number)

            if subsection_number is not None:
                subsection_lines.append(line)
                add_page(subsection_pages, page_number)

    flush_parent()

    for index, item in enumerate(results):
        item.display_order = index

    return results

def parse_sections(
    text: str,
    document_type: str = "act",
    language: str = "en",
) -> list[ParsedSection]:

    if document_type not in {"act", "rules"}:
        raise ValueError("document_type must be 'act' or 'rules'")

    if language not in {"en", "all"}:
        raise ValueError("language must be 'en' or 'all'")

    if not text or not text.strip():
        return []

    normalized = text.replace("\r\n", "\n").replace("\r", "\n")
    lines = [(None, line) for line in normalized.split("\n")]

    return _parse_lines(lines, document_type, language)


def parse_pages(
    pages: list[tuple[int, str]],
    document_type: str = "act",
    language: str = "en",
) -> list[ParsedSection]:

    if document_type not in {"act", "rules"}:
        raise ValueError("document_type must be 'act' or 'rules'")

    if language not in {"en", "all"}:
        raise ValueError("language must be 'en' or 'all'")

    lines = []

    for page_number, page_text in pages:
        for line in page_text.replace("\r\n", "\n").replace(
            "\r", "\n"
        ).split("\n"):
            lines.append((page_number, line))

    return _parse_lines(lines, document_type, language)
