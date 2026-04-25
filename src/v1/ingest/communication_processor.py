from pathlib import Path
from textwrap import dedent
from .models import CommunicationRecord
from .entity_index import EntityIndex
from . import llm


SYSTEM_PROMPT = dedent("""\
    You are updating a Wikipedia-style article about an entity in a company's internal knowledge graph.

    You will receive:
    1. The current page content (frontmatter + body)
    2. A new communication (email, conversation, or support chat) involving this entity
    3. Context about the entity

    Decide whether this communication is notable enough to update the article. Most communications are routine and don't warrant an update. Only update if the communication reveals:
    - A new project, initiative, or responsibility
    - A status change on something already mentioned
    - A notable collaboration or relationship
    - Something that would help someone understand what this person/org is currently working on

    If you decide to update, rewrite the full article body (not the frontmatter) incorporating the new information. Preserve existing content — extend or invalidate specific parts, don't rewrite from scratch.

    If the communication is not notable, respond with exactly: NO_UPDATE

    Rules:
    - Use [[Type/id|Display Name]] syntax for entity references.
    - Maintain the existing section structure where possible.
    - When new info contradicts existing info on the same topic, replace the old with the new (state-carrying).
    - When new info adds to a different topic, append (cumulative).""")


def process_communication(
    comm: CommunicationRecord,
    entity_index: EntityIndex,
    output_dir: Path,
):
    for participant_id in comm.participants:
        entry = entity_index.get_by_id(participant_id)
        if not entry:
            continue

        page_path = output_dir / entry.entity_type / f"{entry.id}.md"
        if not page_path.exists():
            continue

        current_content = page_path.read_text()

        index_lines = []
        for pid in comm.participants:
            if pid != participant_id:
                e = entity_index.get_by_id(pid)
                if e:
                    index_lines.append(f"{pid} → {e.entity_type}/{e.id} ({e.name})")
        index_context = "\n".join(index_lines) if index_lines else "(no other participants)"

        user_prompt = dedent(f"""\
            Current page content:
            {current_content}

            New communication ({comm.raw_data.get('date', comm.date)}):
            {_format_communication(comm)}

            Other participants:
            {index_context}

            Should this update the article? If yes, write the full updated body. If no, respond with NO_UPDATE.""")

        result = llm.generate(SYSTEM_PROMPT, user_prompt)

        if result.strip() == "NO_UPDATE":
            continue

        frontmatter, _ = _split_frontmatter(current_content)
        page_path.write_text(f"{frontmatter}\n{result}\n")


def _format_communication(comm: CommunicationRecord) -> str:
    raw = comm.raw_data
    if "subject" in raw:
        return f"Email from {raw.get('sender_name', '?')} to {raw.get('recipient_name', '?')}\nSubject: {raw['subject']}\n\n{raw.get('body', '')[:1000]}"
    elif "text" in raw and "conversation_id" in raw:
        return f"Conversation:\n{raw['text'][:1000]}"
    elif "text" in raw and "chat_id" in raw:
        return f"Support chat about {raw.get('product_name', '?')}:\n{raw['text'][:1000]}"
    return str(raw)[:1000]


def _split_frontmatter(content: str) -> tuple[str, str]:
    if not content.startswith("---"):
        return "", content
    end = content.index("---", 3)
    frontmatter = content[:end + 3]
    body = content[end + 3:].strip()
    return frontmatter, body
