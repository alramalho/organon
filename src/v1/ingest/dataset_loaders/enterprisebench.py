import json
from pathlib import Path
from ..models import EntityRecord, CommunicationRecord


def _slug(name: str) -> str:
    return name.lower().replace(" ", "-").replace(",", "").replace(".", "")


def load(base_path: str) -> tuple[list[EntityRecord], list[CommunicationRecord]]:
    base = Path(base_path)
    entities: list[EntityRecord] = []
    comms: list[CommunicationRecord] = []

    entities.extend(_load_employees(base))
    entities.extend(_load_clients(base))
    entities.extend(_load_vendors(base))
    entities.extend(_load_products(base))
    entities.extend(_load_tickets(base))
    entities.extend(_load_repos(base))
    entities.extend(_load_overflow(base))
    entities.extend(_load_posts(base))

    comms.extend(_load_emails(base))
    comms.extend(_load_conversations(base))
    comms.extend(_load_support_chats(base))

    comms.sort(key=lambda c: c.date)

    return entities, comms


def _load_employees(base: Path) -> list[EntityRecord]:
    path = base / "Human_Resource_Management" / "Employees" / "employees.json"
    data = json.loads(path.read_text())
    records = []
    for e in data:
        related = []
        if e.get("reports_to"):
            related.append(e["reports_to"])
        related.extend(e.get("reportees", []))

        records.append(EntityRecord(
            entity_type="Person",
            id=e["emp_id"],
            frontmatter={
                "name": e["Name"],
                "type": "Person",
                "department": e["category"],
                "is_external": False,
                "reports_to": e.get("reports_to", ""),
            },
            raw_data=e,
            related_entities=related,
        ))
    return records


def _load_clients(base: Path) -> list[EntityRecord]:
    path = base / "Business_and_Management" / "clients.json"
    data = json.loads(path.read_text())
    records = []
    for c in data:
        slug = _slug(c["business_name"])
        related = []
        if c.get("business_representative_employee"):
            related.append(c["business_representative_employee"])

        records.append(EntityRecord(
            entity_type="Organization",
            id=slug,
            frontmatter={
                "name": c["business_name"],
                "type": "Organization",
                "relationship": "client",
            },
            raw_data=c,
            related_entities=related,
        ))
    return records


def _load_vendors(base: Path) -> list[EntityRecord]:
    path = base / "Business_and_Management" / "vendors.json"
    data = json.loads(path.read_text())
    records = []
    for v in data:
        slug = _slug(v["business_name"])
        related = []
        if v.get("management_representative_employee"):
            related.append(v["management_representative_employee"])

        records.append(EntityRecord(
            entity_type="Organization",
            id=slug,
            frontmatter={
                "name": v["business_name"],
                "type": "Organization",
                "relationship": "vendor",
            },
            raw_data=v,
            related_entities=related,
        ))
    return records


def _load_products(base: Path) -> list[EntityRecord]:
    path = base / "Customer_Relation_Management" / "products.json"
    data = json.loads(path.read_text())
    records = []
    for p in data:
        records.append(EntityRecord(
            entity_type="Product",
            id=p["product_id"],
            frontmatter={
                "name": p["product_name"],
                "type": "Product",
            },
            raw_data=p,
            related_entities=[],
        ))
    return records


def _load_tickets(base: Path) -> list[EntityRecord]:
    path = base / "IT_Service_Management" / "it_tickets.json"
    data = json.loads(path.read_text())
    records = []
    for t in data:
        related = [t["emp_id"]]
        if t.get("raised_by_emp_id"):
            related.append(t["raised_by_emp_id"])

        records.append(EntityRecord(
            entity_type="Ticket",
            id=str(t["id"]),
            frontmatter={
                "type": "Ticket",
                "id": str(t["id"]),
            },
            raw_data=t,
            related_entities=related,
        ))
    return records


def _load_repos(base: Path) -> list[EntityRecord]:
    path = base / "Workspace" / "GitHub" / "GitHub.json"
    data = json.loads(path.read_text())
    records = []
    for r in data:
        slug = _slug(r["repo_name"])
        records.append(EntityRecord(
            entity_type="Repository",
            id=slug,
            frontmatter={
                "name": r["repo_name"],
                "type": "Repository",
            },
            raw_data=r,
            related_entities=[r["emp_id"]],
        ))
    return records


def _load_overflow(base: Path) -> list[EntityRecord]:
    path = base / "Inazuma_Overflow" / "overflow.json"
    data = json.loads(path.read_text())
    records = []
    for p in data:
        records.append(EntityRecord(
            entity_type="Knowledge",
            id=f"overflow-{p['Id']}",
            frontmatter={
                "type": "Knowledge",
                "title": p.get("Title", ""),
                "id": f"overflow-{p['Id']}",
            },
            raw_data=p,
            related_entities=[p["employee_id"]],
        ))
    return records


def _load_posts(base: Path) -> list[EntityRecord]:
    path = base / "Enterprise Social Platform" / "posts.json"
    data = json.loads(path.read_text())
    records = []
    for p in data:
        post_id = p.get("post_id", p.get("id", ""))
        records.append(EntityRecord(
            entity_type="Knowledge",
            id=f"post-{post_id}",
            frontmatter={
                "type": "Knowledge",
                "title": p.get("title", p.get("Title", "")),
                "id": f"post-{post_id}",
            },
            raw_data=p,
            related_entities=[p["emp_id"]],
        ))
    return records


def _load_emails(base: Path) -> list[CommunicationRecord]:
    path = base / "Enterprise_mail_system" / "emails.json"
    data = json.loads(path.read_text())
    records = []
    for e in data:
        participants = [e["sender_emp_id"], e["recipient_emp_id"]]
        records.append(CommunicationRecord(
            date=e["date"],
            participants=participants,
            raw_data=e,
        ))
    return records


def _load_conversations(base: Path) -> list[CommunicationRecord]:
    path = base / "Collaboration_tools" / "conversations.json"
    data = json.loads(path.read_text())
    records = []
    for c in data:
        participants = [c["sender_emp_id"], c["recipient_emp_id"]]
        records.append(CommunicationRecord(
            date=c["date"],
            participants=participants,
            raw_data=c,
        ))
    return records


def _load_support_chats(base: Path) -> list[CommunicationRecord]:
    path = base / "Customer_Relation_Management" / "Customer Support" / "customer_support_chats.json"
    data = json.loads(path.read_text())
    records = []
    for c in data:
        participants = [c["emp_id"]]
        records.append(CommunicationRecord(
            date=c["interaction_date"],
            participants=participants,
            raw_data=c,
        ))
    return records
