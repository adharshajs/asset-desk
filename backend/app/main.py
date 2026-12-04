from contextlib import asynccontextmanager
from datetime import date

from fastapi import Depends, FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from pydantic import ValidationError
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from . import ai
from . import cleaning as c
from .config import get_settings
from .database import Base, SessionLocal, engine, get_db
from .importer import import_csv
from .models import Device, Suggestion
from .schemas import DeviceOut, DevicePage, DeviceUpdate, REQUIRED_FIELDS, SuggestionOut


@asynccontextmanager
async def lifespan(app: FastAPI):
    Base.metadata.create_all(engine)
    with SessionLocal() as db:
        app.state.import_stats = import_csv(db, get_settings().data_path)
    yield


app = FastAPI(title="Asset Desk API", version="1.0.0", lifespan=lifespan)
app.add_middleware(CORSMiddleware, allow_origins=["http://localhost:5173", "http://localhost:3000"],
                   allow_methods=["*"], allow_headers=["*"])


# ---- helpers ---------------------------------------------------------------

def duplicate_serials(db: Session) -> set[str]:
    rows = db.execute(
        select(Device.serial_number).where(Device.serial_number.is_not(None))
        .group_by(Device.serial_number).having(func.count() > 1)
    ).scalars()
    return set(rows)


def to_out(d: Device, dups: set[str]) -> DeviceOut:
    out = DeviceOut.model_validate(d)
    out.issues = c.detect_issues(d, dups)
    return out


def get_device_or_404(db: Session, device_id: int) -> Device:
    d = db.get(Device, device_id)
    if not d:
        raise HTTPException(404, f"Device {device_id} not found")
    return d


def apply_changes(d: Device, changes: dict) -> None:
    """Apply validated changes, enforcing required fields and date order."""
    for field, value in changes.items():
        if value is None and field in REQUIRED_FIELDS:
            raise HTTPException(422, f"{field} cannot be empty")
    if "purchase_date" in changes or "warranty_end" in changes:
        purchase = changes.get("purchase_date", d.purchase_date)
        warranty = changes.get("warranty_end", d.warranty_end)
        if purchase and warranty and warranty < purchase:
            raise HTTPException(422, "warranty_end cannot be before purchase_date")
    for field, value in changes.items():
        setattr(d, field, value)


# ---- devices ---------------------------------------------------------------

SORTABLE = {
    "asset_tag": Device.asset_tag, "serial_number": Device.serial_number, "device_type": Device.device_type,
    "manufacturer": Device.manufacturer, "model": Device.model, "status": Device.status,
    "assigned_to": Device.assigned_to, "country": Device.country, "purchase_date": Device.purchase_date,
    "warranty_end": Device.warranty_end, "cost": Device.cost,
}


@app.get("/api/health")
def health():
    return {"status": "ok"}


@app.get("/api/meta")
def meta():
    return {"countries": c.COUNTRIES, "statuses": c.STATUSES, "device_types": c.DEVICE_TYPES,
            "issue_labels": c.ISSUE_LABELS, "llm_mode": get_settings().llm_mode}


@app.get("/api/devices", response_model=DevicePage)
def list_devices(
    search: str | None = None,
    country: str | None = None,
    status: str | None = None,
    device_type: str | None = None,
    has_issues: bool = False,
    sort_by: str = "asset_tag",
    sort_dir: str = Query("asc", pattern="^(asc|desc)$"),
    page: int = Query(1, ge=1),
    page_size: int = Query(25, ge=1, le=100),
    db: Session = Depends(get_db),
):
    if sort_by not in SORTABLE:
        raise HTTPException(422, f"sort_by must be one of {sorted(SORTABLE)}")
    q = select(Device)
    if search:
        like = f"%{search.strip()}%"
        q = q.where(or_(*(col.ilike(like) for col in (
            Device.asset_tag, Device.serial_number, Device.model, Device.manufacturer, Device.assigned_to))))
    if country:
        q = q.where(Device.country == country)
    if status:
        q = q.where(Device.status == status)
    if device_type:
        q = q.where(Device.device_type == device_type)
    col = SORTABLE[sort_by]
    q = q.order_by(col.desc() if sort_dir == "desc" else col.asc(), Device.id)

    dups = duplicate_serials(db)
    if has_issues:
        # Issues are computed in Python, so filter in memory (fine at this data size).
        flagged = [d for d in db.scalars(q) if c.detect_issues(d, dups)]
        total = len(flagged)
        rows = flagged[(page - 1) * page_size: page * page_size]
    else:
        total = db.scalar(select(func.count()).select_from(q.subquery())) or 0
        rows = db.scalars(q.limit(page_size).offset((page - 1) * page_size)).all()
    return DevicePage(items=[to_out(d, dups) for d in rows], total=total, page=page, page_size=page_size)


@app.get("/api/devices/{device_id}", response_model=DeviceOut)
def get_device(device_id: int, db: Session = Depends(get_db)):
    return to_out(get_device_or_404(db, device_id), duplicate_serials(db))


@app.patch("/api/devices/{device_id}", response_model=DeviceOut)
def update_device(device_id: int, body: DeviceUpdate, db: Session = Depends(get_db)):
    d = get_device_or_404(db, device_id)
    changes = {k: getattr(body, k) for k in body.model_fields_set}
    apply_changes(d, changes)
    db.commit()
    return to_out(d, duplicate_serials(db))


@app.get("/api/summary")
def summary(db: Session = Depends(get_db)):
    def counts(col):
        return {k: n for k, n in db.execute(select(col, func.count()).group_by(col).order_by(func.count().desc()))}

    dups = duplicate_serials(db)
    with_issues = sum(1 for d in db.scalars(select(Device)) if c.detect_issues(d, dups))
    pending = db.scalar(select(func.count()).select_from(Suggestion).where(Suggestion.status == "pending")) or 0
    return {
        "total": db.scalar(select(func.count()).select_from(Device)) or 0,
        "with_issues": with_issues,
        "pending_suggestions": pending,
        "by_status": counts(Device.status),
        "by_country": counts(Device.country),
        "by_type": counts(Device.device_type),
    }


# ---- AI assistant ----------------------------------------------------------

def _suggestion_out(s: Suggestion, tag: str) -> SuggestionOut:
    out = SuggestionOut.model_validate(s)
    out.asset_tag = tag
    return out


def _fmt(value) -> str | None:
    if value is None:
        return None
    return value.isoformat() if isinstance(value, date) else str(value)


@app.post("/api/ai/scan")
def ai_scan(db: Session = Depends(get_db)):
    """Find records with fixable problems and ask the model for suggestions (max 20 devices per scan)."""
    dups = duplicate_serials(db)
    already = set(db.scalars(select(Suggestion.device_id)))
    candidates = []
    for d in db.scalars(select(Device).order_by(Device.id)):
        if d.id in already:
            continue
        fixable = [i for i in c.detect_issues(d, dups) if i in c.AI_FIXABLE]
        if fixable:
            candidates.append((d, fixable))
    batch = candidates[: ai.BATCH_SIZE]
    if not batch:
        return {"mode": get_settings().llm_mode, "analysed": 0, "created": 0, "discarded": 0, "remaining": 0}

    records = [{
        "asset_tag": d.asset_tag, "device_type": d.device_type, "manufacturer": d.manufacturer,
        "model": d.model, "status": d.status, "assigned_to": d.assigned_to, "country": d.country,
        "purchase_date": _fmt(d.purchase_date), "warranty_end": _fmt(d.warranty_end),
        "cost": d.cost, "issues": issues,
    } for d, issues in batch]
    model_costs: dict[str, list[float]] = {}
    for model, cost in db.execute(select(Device.model, Device.cost).where(Device.cost > 0)):
        model_costs.setdefault(model, []).append(cost)

    try:
        response, source = ai.run_model(records, model_costs)
    except ai.AIError as e:
        raise HTTPException(502, str(e))

    by_tag = {d.asset_tag: d for d, _ in batch}
    created = discarded = 0
    for raw in response.suggestions:
        try:
            draft = ai.SuggestionDraft.model_validate(raw)
            device = by_tag.get(draft.asset_tag)
            if device is None:
                raise ValueError("unknown asset tag")
            clean = ai.validate_value(draft.field, draft.suggested_value)
            if _fmt(clean) == _fmt(getattr(device, draft.field)):
                raise ValueError("no change")
        except (ValidationError, ValueError):
            discarded += 1
            continue
        db.add(Suggestion(
            device_id=device.id, field=draft.field, current_value=_fmt(getattr(device, draft.field)),
            suggested_value=_fmt(clean), reason=draft.reason, confidence=draft.confidence, source=source))
        created += 1
    db.commit()
    return {"mode": source, "analysed": len(batch), "created": created, "discarded": discarded,
            "remaining": len(candidates) - len(batch)}


@app.get("/api/suggestions", response_model=list[SuggestionOut])
def list_suggestions(status: str = "pending", db: Session = Depends(get_db)):
    rows = db.execute(
        select(Suggestion, Device.asset_tag).join(Device, Device.id == Suggestion.device_id)
        .where(Suggestion.status == status).order_by(Suggestion.id)
    ).all()
    return [_suggestion_out(s, tag) for s, tag in rows]


def _pending_suggestion(db: Session, suggestion_id: int) -> Suggestion:
    s = db.get(Suggestion, suggestion_id)
    if not s:
        raise HTTPException(404, f"Suggestion {suggestion_id} not found")
    if s.status != "pending":
        raise HTTPException(409, f"Suggestion was already {s.status}")
    return s


@app.post("/api/suggestions/{suggestion_id}/approve", response_model=SuggestionOut)
def approve_suggestion(suggestion_id: int, db: Session = Depends(get_db)):
    s = _pending_suggestion(db, suggestion_id)
    d = get_device_or_404(db, s.device_id)
    if _fmt(getattr(d, s.field)) != s.current_value:
        raise HTTPException(409, "The record changed since this suggestion was made. Reject it and scan again.")
    try:
        value = ai.validate_value(s.field, s.suggested_value)
    except ValidationError:
        raise HTTPException(422, "Suggested value is no longer valid")
    apply_changes(d, {s.field: value})
    s.status = "approved"
    db.commit()
    return _suggestion_out(s, d.asset_tag)


@app.post("/api/suggestions/{suggestion_id}/reject", response_model=SuggestionOut)
def reject_suggestion(suggestion_id: int, db: Session = Depends(get_db)):
    s = _pending_suggestion(db, suggestion_id)
    s.status = "rejected"
    db.commit()
    return _suggestion_out(s, get_device_or_404(db, s.device_id).asset_tag)
