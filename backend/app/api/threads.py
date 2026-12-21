
import html
import re
from datetime import datetime, timezone
from typing import Any, Literal

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import HTMLResponse
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.api.auth import get_current_user
from app.database.connection import get_db
from app.database.models import (
    LegalDocument,
    LegalSection,
    ResearchMessage,
    ResearchPin,
    ResearchThread,
    User,
)

router = APIRouter(prefix="/api/threads", tags=["Research Threads"])


# ---------- Request schemas ----------

class ThreadCreate(BaseModel):
    title: str = Field(min_length=1, max_length=300)


class MessageCreate(BaseModel):
    role: Literal["user", "assistant"]
    content: str = Field(min_length=1)
    citations: list[dict[str, Any]] | dict[str, Any] | None = None


class PinCreate(BaseModel):
    message_id: int | None = None
    pin_type: Literal["finding", "source", "note"] = "finding"
    title: str = Field(min_length=1, max_length=500)
    content: str = Field(min_length=1)
    source_document_id: int | None = None
    source_section_id: int | None = None
    citation_data: list[dict[str, Any]] | dict[str, Any] | None = None


# ---------- Authentication / ownership ----------

def get_thread_or_404(
    db: Session,
    thread_id: int,
    user_id: int,
) -> ResearchThread:
    thread = (
        db.query(ResearchThread)
        .filter(
            ResearchThread.id == thread_id,
            ResearchThread.user_id == user_id,
        )
        .first()
    )

    if thread is None:
        raise HTTPException(
            status_code=404,
            detail="Research thread not found",
        )

    return thread


# ---------- Serialization helpers ----------

def serialize_message(message: ResearchMessage):
    return {
        "id": message.id,
        "thread_id": message.thread_id,
        "role": message.role,
        "content": message.content,
        "citations": message.citations,
        "created_at": (
            message.created_at.isoformat()
            if message.created_at else None
        ),
    }


def serialize_pin(pin: ResearchPin):
    return {
        "id": pin.id,
        "thread_id": pin.thread_id,
        "message_id": pin.message_id,
        "pin_type": pin.pin_type,
        "title": pin.title,
        "content": pin.content,
        "source_document_id": pin.source_document_id,
        "source_section_id": pin.source_section_id,
        "citation_data": pin.citation_data,
        "created_at": (
            pin.created_at.isoformat()
            if pin.created_at else None
        ),
    }


# ---------- Printable note helpers ----------

def format_datetime(value):
    if not value:
        return "Not available"

    if isinstance(value, str):
        return html.escape(value)

    return html.escape(
        value.strftime("%d %b %Y, %I:%M %p UTC")
    )


def render_markdown(content: str) -> str:
    """
    Safely render common Markdown elements.
    Raw HTML is escaped before formatting.
    """
    if not content:
        return ""

    lines = content.splitlines()
    output = []
    paragraph = []
    in_list = False
    list_type = None
    in_code = False
    code_lines = []

    def inline_format(value):
        value = html.escape(value, quote=True)
        value = re.sub(r"`([^`]+)`", r"<code>\1</code>", value)
        value = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", value)
        value = re.sub(
            r"(?<!\*)\*([^*]+)\*(?!\*)",
            r"<em>\1</em>",
            value,
        )
        return value

    def close_list():
        nonlocal in_list, list_type

        if in_list:
            output.append(f"</{list_type}>")
            in_list = False
            list_type = None

    def flush_paragraph():
        if paragraph:
            output.append(
                f"<p>{inline_format(' '.join(paragraph))}</p>"
            )
            paragraph.clear()

    def split_table_row(line):
        return [
            cell.strip()
            for cell in line.strip().strip("|").split("|")
        ]

    def is_table_separator(line):
        cells = split_table_row(line)

        return bool(cells) and all(
            re.fullmatch(r":?-{3,}:?", cell)
            for cell in cells
        )

    def render_table(header_line, body_lines):
        headers = split_table_row(header_line)

        output.append("<div class='table-wrapper'><table>")
        output.append("<thead><tr>")

        for cell in headers:
            output.append(f"<th>{inline_format(cell)}</th>")

        output.append("</tr></thead><tbody>")

        for line in body_lines:
            cells = split_table_row(line)
            output.append("<tr>")

            for index in range(len(headers)):
                cell = cells[index] if index < len(cells) else ""
                output.append(f"<td>{inline_format(cell)}</td>")

            output.append("</tr>")

        output.append("</tbody></table></div>")

    i = 0

    while i < len(lines):
        stripped = lines[i].strip()

        if stripped.startswith("```") or stripped.startswith("~~~"):
            flush_paragraph()
            close_list()

            if in_code:
                output.append(
                    "<pre><code>"
                    + html.escape("\n".join(code_lines))
                    + "</code></pre>"
                )
                code_lines.clear()
                in_code = False
            else:
                in_code = True

            i += 1
            continue

        if in_code:
            code_lines.append(lines[i])
            i += 1
            continue

        if not stripped:
            flush_paragraph()
            close_list()
            i += 1
            continue

        if (
            "|" in stripped
            and i + 1 < len(lines)
            and is_table_separator(lines[i + 1].strip())
        ):
            flush_paragraph()
            close_list()

            header = stripped
            i += 2
            body = []

            while i < len(lines) and "|" in lines[i].strip():
                body.append(lines[i].strip())
                i += 1

            render_table(header, body)
            continue

        heading = re.match(r"^(#{1,6})\s+(.+)$", stripped)

        if heading:
            flush_paragraph()
            close_list()

            level = min(len(heading.group(1)), 4)

            output.append(
                f"<h{level}>{inline_format(heading.group(2))}</h{level}>"
            )

            i += 1
            continue

        if re.match(r"^[-*_]{3,}$", stripped):
            flush_paragraph()
            close_list()
            output.append("<hr>")
            i += 1
            continue

        unordered = re.match(r"^[-*+]\s+(.+)$", stripped)
        ordered = re.match(r"^\d+[.)]\s+(.+)$", stripped)

        if unordered or ordered:
            flush_paragraph()

            required_type = "ul" if unordered else "ol"

            if in_list and list_type != required_type:
                close_list()

            if not in_list:
                output.append(f"<{required_type}>")
                in_list = True
                list_type = required_type

            item = (
                unordered.group(1)
                if unordered else ordered.group(1)
            )

            output.append(f"<li>{inline_format(item)}</li>")
            i += 1
            continue

        if stripped.startswith(">"):
            flush_paragraph()
            close_list()

            quote = stripped[1:].strip()

            output.append(
                f"<blockquote><p>{inline_format(quote)}</p></blockquote>"
            )

            i += 1
            continue

        close_list()
        paragraph.append(stripped)
        i += 1

    if in_code:
        output.append(
            "<pre><code>"
            + html.escape("\n".join(code_lines))
            + "</code></pre>"
        )

    flush_paragraph()
    close_list()

    return "\n".join(output)


def render_metadata(value):
    if value is None:
        return '<span class="muted">No citation metadata available.</span>'

    if isinstance(value, dict):
        if not value:
            return '<span class="muted">No citation metadata available.</span>'

        items = []

        for key, item in value.items():
            label = html.escape(
                str(key).replace("_", " ").title()
            )

            items.append(
                f"<li><strong>{label}:</strong> "
                f"{render_metadata(item)}</li>"
            )

        return (
            "<ul class='metadata-list'>"
            + "".join(items)
            + "</ul>"
        )

    if isinstance(value, list):
        if not value:
            return '<span class="muted">No citations recorded.</span>'

        return (
            "<ol class='citation-list' style='list-style-type: decimal;'>"
            + "".join(
                f"<li>{render_metadata(item)}</li>"
                for item in value
            )
            + "</ol>"
        )

    return html.escape(str(value))


# ---------- Thread endpoints ----------

@router.post("")
def create_thread(
    request: ThreadCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    title = request.title.strip()

    if not title:
        raise HTTPException(
            status_code=422,
            detail="Thread title cannot be empty.",
        )

    thread = ResearchThread(
        title=title,
        user_id=current_user.id,
    )

    db.add(thread)
    db.commit()
    db.refresh(thread)

    return {
        "id": thread.id,
        "title": thread.title,
        "created_at": (
            thread.created_at.isoformat()
            if thread.created_at else None
        ),
        "updated_at": (
            thread.updated_at.isoformat()
            if thread.updated_at else None
        ),
        "message_count": 0,
        "pin_count": 0,
    }


@router.get("")
def list_threads(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    threads = (
        db.query(ResearchThread)
        .filter(ResearchThread.user_id == current_user.id)
        .order_by(
            ResearchThread.updated_at.desc(),
            ResearchThread.id.desc(),
        )
        .all()
    )

    results = []

    for thread in threads:
        results.append({
            "id": thread.id,
            "title": thread.title,
            "created_at": (
                thread.created_at.isoformat()
                if thread.created_at else None
            ),
            "updated_at": (
                thread.updated_at.isoformat()
                if thread.updated_at else None
            ),
            "message_count": (
                db.query(ResearchMessage)
                .filter(ResearchMessage.thread_id == thread.id)
                .count()
            ),
            "pin_count": (
                db.query(ResearchPin)
                .filter(ResearchPin.thread_id == thread.id)
                .count()
            ),
        })

    return {
        "total": len(results),
        "threads": results,
    }


@router.get("/{thread_id}")
def get_thread(
    thread_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    thread = get_thread_or_404(
        db, thread_id, current_user.id
    )

    messages = (
        db.query(ResearchMessage)
        .filter(ResearchMessage.thread_id == thread_id)
        .order_by(
            ResearchMessage.created_at.asc(),
            ResearchMessage.id.asc(),
        )
        .all()
    )

    pins = (
        db.query(ResearchPin)
        .filter(ResearchPin.thread_id == thread_id)
        .order_by(
            ResearchPin.created_at.desc(),
            ResearchPin.id.desc(),
        )
        .all()
    )

    return {
        "id": thread.id,
        "title": thread.title,
        "created_at": (
            thread.created_at.isoformat()
            if thread.created_at else None
        ),
        "updated_at": (
            thread.updated_at.isoformat()
            if thread.updated_at else None
        ),
        "messages": [
            serialize_message(message) for message in messages
        ],
        "pins": [
            serialize_pin(pin) for pin in pins
        ],
    }


# ---------- Printable research note ----------

@router.get("/{thread_id}/note", response_class=HTMLResponse)
def get_printable_note(
    thread_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    thread = get_thread_or_404(
        db, thread_id, current_user.id
    )

    messages = (
        db.query(ResearchMessage)
        .filter(ResearchMessage.thread_id == thread_id)
        .order_by(
            ResearchMessage.created_at.asc(),
            ResearchMessage.id.asc(),
        )
        .all()
    )

    pins = (
        db.query(ResearchPin)
        .filter(ResearchPin.thread_id == thread_id)
        .order_by(
            ResearchPin.created_at.asc(),
            ResearchPin.id.asc(),
        )
        .all()
    )

    safe_title = html.escape(thread.title)
    message_sections = []

    for index, message in enumerate(messages, start=1):
        role = (
            "Research Question"
            if message.role == "user"
            else "Research Answer"
        )

        role_class = (
            "user" if message.role == "user" else "assistant"
        )

        citations_html = ""

        if message.citations:
            citations_html = (
                "<div class='citations'>"
                "<h4>Sources and citations</h4>"
                f"{render_metadata(message.citations)}"
                "</div>"
            )

        message_sections.append(
            f"""
            <section class="message {role_class}">
                <div class="message-heading">
                    <h3>{role} {index if message.role == "user" else ""}</h3>
                    <span>{format_datetime(message.created_at)}</span>
                </div>
                <div class="message-content">
                    {render_markdown(message.content)}
                </div>
                {citations_html}
            </section>
            """
        )

    if not message_sections:
        message_sections.append(
            "<p class='muted'>No messages in this thread.</p>"
        )

    pin_sections = []

    for pin in pins:
        pin_type = html.escape(pin.pin_type.title())
        pin_title = html.escape(pin.title)

        source_details = ""

        if pin.source_document_id is not None:
            source_details += (
                f"<p><strong>Document ID:</strong> "
                f"{pin.source_document_id}</p>"
            )

        if pin.source_section_id is not None:
            source_details += (
                f"<p><strong>Section ID:</strong> "
                f"{pin.source_section_id}</p>"
            )

        citation_html = ""

        if pin.citation_data:
            citation_html = (
                "<div class='citations'>"
                "<h4>Source details</h4>"
                f"{render_metadata(pin.citation_data)}"
                "</div>"
            )

        pin_sections.append(
            f"""
            <section class="pin">
                <div class="pin-heading">
                    <span class="pin-type">{pin_type}</span>
                    <span>{format_datetime(pin.created_at)}</span>
                </div>
                <h3>{pin_title}</h3>
                <div class="message-content">
                    {render_markdown(pin.content)}
                </div>
                {source_details}
                {citation_html}
            </section>
            """
        )

    if not pin_sections:
        pin_sections.append(
            "<p class='muted'>No pinned findings or notes.</p>"
        )

    generated_at = datetime.now(timezone.utc).strftime(
        "%d %b %Y, %I:%M %p UTC"
    )

    document = f"""
    <!DOCTYPE html>
    <html lang="en">
    <head>
        <meta charset="UTF-8">
        <meta name="viewport" content="width=device-width, initial-scale=1.0">
        <title>{safe_title} - Research Note</title>
        <style>
            * {{ box-sizing: border-box; }}

            body {{
                margin: 0;
                padding: 36px;
                background: #f3f5f9;
                color: #202938;
                font-family: Arial, Helvetica, sans-serif;
                line-height: 1.65;
            }}

            .document {{
                max-width: 900px;
                margin: 0 auto;
                padding: 48px;
                background: #ffffff;
                border: 1px solid #e1e6ef;
                border-radius: 12px;
            }}

            .topbar {{
                display: flex;
                justify-content: space-between;
                align-items: center;
                gap: 16px;
                margin-bottom: 30px;
            }}

            .brand {{
                color: #3949ab;
                font-weight: 700;
                letter-spacing: 1px;
                font-size: 13px;
            }}

            .print-button {{
                border: 0;
                border-radius: 7px;
                padding: 11px 18px;
                color: white;
                background: #3949ab;
                font-weight: 600;
                cursor: pointer;
            }}

            h1 {{
                margin: 0 0 10px;
                font-size: 30px;
                line-height: 1.3;
                overflow-wrap: anywhere;
            }}

            h2 {{
                margin-top: 38px;
                padding-bottom: 10px;
                border-bottom: 2px solid #e6eaf2;
                font-size: 21px;
            }}

            h3 {{ font-size: 17px; }}
            h4 {{ margin-bottom: 8px; font-size: 14px; }}

            .subtitle, .muted {{
                color: #687386;
                font-size: 13px;
            }}

            .metadata {{
                display: flex;
                flex-wrap: wrap;
                gap: 24px;
                margin: 22px 0 30px;
                padding: 16px;
                background: #f6f7fb;
                border-radius: 8px;
                font-size: 13px;
            }}

            .message, .pin {{
                margin: 20px 0;
                padding: 22px;
                border: 1px solid #e2e7ef;
                border-radius: 9px;
                break-inside: avoid;
            }}

            .user {{ border-left: 4px solid #7b879b; }}
            .assistant {{ border-left: 4px solid #3949ab; }}
            .pin {{ border-left: 4px solid #16866b; }}

            .message-heading, .pin-heading {{
                display: flex;
                justify-content: space-between;
                gap: 12px;
                align-items: center;
                color: #687386;
                font-size: 12px;
            }}

            .message-heading h3 {{
                margin: 0;
                color: #202938;
            }}

            .message-content {{
                overflow-wrap: anywhere;
                white-space: normal;
            }}

            .message-content p {{ margin: 12px 0; }}
            .message-content li {{ margin: 5px 0; }}

            .message-content blockquote {{
                margin: 12px 0;
                padding: 8px 16px;
                border-left: 3px solid #aab4c5;
                background: #f6f7fb;
            }}

            .message-content code {{
                padding: 2px 5px;
                background: #eef1f6;
                border-radius: 4px;
                font-family: Consolas, monospace;
            }}

            .message-content table {{
                width: 100%;
                border-collapse: collapse;
                margin: 16px 0;
                font-size: 13px;
            }}

            .message-content th,
            .message-content td {{
                border: 1px solid #dce2ec;
                padding: 10px;
                text-align: left;
                vertical-align: top;
            }}

            .message-content th {{
                background: #f0f2f8;
                font-weight: 700;
            }}

            .message-content th:last-child,
            .message-content td:last-child {{
                width: 90px;
                min-width: 90px;
                white-space: nowrap;
                text-align: center;
            }}

            .message-content pre {{
                padding: 14px;
                background: #f1f3f7;
                border-radius: 7px;
                overflow-wrap: anywhere;
                white-space: pre-wrap;
            }}

            .message-content pre code {{
                padding: 0;
                background: transparent;
            }}

            .table-wrapper {{
                width: 100%;
                overflow-x: auto;
            }}

            .citations {{
                margin-top: 18px;
                padding-top: 12px;
                border-top: 1px solid #e6eaf2;
                font-size: 13px;
            }}

            .metadata-list, .citation-list {{
                padding-left: 22px;
            }}

            .metadata-list li, .citation-list li {{
                margin: 5px 0;
                overflow-wrap: anywhere;
            }}

            .pin-type {{
                color: #16866b;
                font-weight: 700;
                text-transform: uppercase;
                letter-spacing: .6px;
            }}

            .footer {{
                margin-top: 45px;
                padding-top: 16px;
                border-top: 1px solid #e6eaf2;
                color: #7a8494;
                font-size: 11px;
                text-align: center;
            }}

            @media print {{
                @page {{ size: A4; margin: 18mm; }}

                body {{
                    padding: 0;
                    background: white;
                    font-size: 11pt;
                }}

                .document {{
                    max-width: none;
                    padding: 0;
                    border: 0;
                    border-radius: 0;
                }}

                .print-button {{ display: none; }}

                .message, .pin {{
                    break-inside: avoid;
                    box-shadow: none;
                }}

                h2 {{ break-after: avoid; }}

                .message-content table {{ font-size: 9pt; }}

                .message-content th,
                .message-content td {{ padding: 6px; }}

                .message-content th:last-child,
                .message-content td:last-child {{
                    width: 75px;
                    min-width: 75px;
                    white-space: nowrap;
                    text-align: center;
                }}
            }}

            @media screen and (max-width: 650px) {{
                body {{ padding: 12px; }}
                .document {{ padding: 22px; }}
                h1 {{ font-size: 24px; }}
                .topbar {{ align-items: flex-start; }}
            }}
        </style>
    </head>

    <body>
        <main class="document">
            <div class="topbar">
                <div class="brand">CEHPOINT · LEGAL RESEARCH</div>
                <button class="print-button" onclick="window.print()">
                    Print / Save as PDF
                </button>
            </div>

            <h1>{safe_title}</h1>
            <p class="subtitle">Research Note</p>

            <div class="metadata">
                <div><strong>Thread ID:</strong> {thread.id}</div>
                <div><strong>Created:</strong> {format_datetime(thread.created_at)}</div>
                <div><strong>Last updated:</strong> {format_datetime(thread.updated_at)}</div>
                <div><strong>Messages:</strong> {len(messages)}</div>
                <div><strong>Pinned items:</strong> {len(pins)}</div>
            </div>

            <h2>Research Conversation</h2>
            {''.join(message_sections)}

            <h2>Pinned Findings and Notes</h2>
            {''.join(pin_sections)}

            <div class="footer">
                Generated by Cehpoint Legal Research Assistant · {generated_at}
                <br>
                This research note records the sources and responses stored in the research thread.
            </div>
        </main>
    </body>
    </html>
    """

    return HTMLResponse(content=document)


# ---------- Message endpoints ----------

@router.post("/{thread_id}/messages")
def add_message(
    thread_id: int,
    request: MessageCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    thread = get_thread_or_404(
        db, thread_id, current_user.id
    )

    message = ResearchMessage(
        thread_id=thread_id,
        role=request.role,
        content=request.content,
        citations=request.citations,
    )

    db.add(message)
    thread.updated_at = datetime.now(timezone.utc)

    db.commit()
    db.refresh(message)
    db.refresh(thread)

    return serialize_message(message)


# ---------- Pin endpoints ----------

@router.post("/{thread_id}/pins")
def create_pin(
    thread_id: int,
    request: PinCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    get_thread_or_404(db, thread_id, current_user.id)

    if request.message_id is not None:
        message = (
            db.query(ResearchMessage)
            .filter(
                ResearchMessage.id == request.message_id,
                ResearchMessage.thread_id == thread_id,
            )
            .first()
        )

        if message is None:
            raise HTTPException(
                status_code=404,
                detail="Message not found in this research thread",
            )

    if request.source_document_id is not None:
        if not db.get(LegalDocument, request.source_document_id):
            raise HTTPException(
                status_code=404,
                detail="Source document not found",
            )

    if request.source_section_id is not None:
        section = db.get(LegalSection, request.source_section_id)

        if section is None:
            raise HTTPException(
                status_code=404,
                detail="Source section not found",
            )

        if (
            request.source_document_id is not None
            and section.document_id != request.source_document_id
        ):
            raise HTTPException(
                status_code=422,
                detail="Source section does not belong to the specified document.",
            )

    pin = ResearchPin(
        thread_id=thread_id,
        message_id=request.message_id,
        pin_type=request.pin_type,
        title=request.title.strip(),
        content=request.content,
        source_document_id=request.source_document_id,
        source_section_id=request.source_section_id,
        citation_data=request.citation_data,
    )

    db.add(pin)
    thread = get_thread_or_404(db, thread_id, current_user.id)
    thread.updated_at = datetime.now(timezone.utc)

    db.commit()
    db.refresh(pin)

    return serialize_pin(pin)


@router.delete("/{thread_id}/pins/{pin_id}")
def delete_pin(
    thread_id: int,
    pin_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    thread = get_thread_or_404(
        db, thread_id, current_user.id
    )

    pin = (
        db.query(ResearchPin)
        .filter(
            ResearchPin.id == pin_id,
            ResearchPin.thread_id == thread_id,
        )
        .first()
    )

    if pin is None:
        raise HTTPException(
            status_code=404,
            detail="Pin not found",
        )

    db.delete(pin)
    thread.updated_at = datetime.now(timezone.utc)

    db.commit()

    return {
        "message": "Pin deleted successfully",
        "pin_id": pin_id,
    }
