"""
Announcement endpoints for the High School Management System API
"""

from fastapi import APIRouter, HTTPException
from typing import Dict, Any, Optional, List
from bson import ObjectId
from datetime import datetime, timezone, date

from ..database import announcements_collection, teachers_collection

router = APIRouter(
    prefix="/announcements",
    tags=["announcements"]
)


def serialize_announcement(doc: dict) -> Dict[str, Any]:
    """Convert a MongoDB document to a JSON-serializable dict."""
    doc = dict(doc)
    doc["id"] = str(doc.pop("_id"))
    # Ensure start_date is always present (as None if not set)
    doc.setdefault("start_date", None)
    return doc


def require_teacher(teacher_username: str):
    """Raise 401 if username does not match a known teacher."""
    teacher = teachers_collection.find_one({"_id": teacher_username})
    if not teacher:
        raise HTTPException(status_code=401, detail="Authentication required")
    return teacher


@router.get("", response_model=List[Dict[str, Any]])
def get_active_announcements():
    """Return all currently active announcements (public)."""
    today = date.today().isoformat()
    query = {
        "expiration_date": {"$gte": today},
        "$or": [
            {"start_date": None},
            {"start_date": {"$lte": today}},
        ],
    }
    return [
        serialize_announcement(doc)
        for doc in announcements_collection.find(query).sort("expiration_date", 1)
    ]


@router.get("/all", response_model=List[Dict[str, Any]])
def get_all_announcements(teacher_username: str):
    """Return every announcement regardless of dates (authenticated teachers only)."""
    require_teacher(teacher_username)
    return [
        serialize_announcement(doc)
        for doc in announcements_collection.find().sort("expiration_date", -1)
    ]


@router.post("", response_model=Dict[str, Any])
def create_announcement(
    title: str,
    message: str,
    expiration_date: str,
    teacher_username: str,
    start_date: Optional[str] = None,
):
    """Create a new announcement (authenticated teachers only)."""
    require_teacher(teacher_username)

    now = datetime.now(timezone.utc).isoformat()
    doc = {
        "title": title,
        "message": message,
        "start_date": start_date if start_date else None,
        "expiration_date": expiration_date,
        "created_at": now,
        "updated_at": now,
    }
    result = announcements_collection.insert_one(doc)
    inserted = announcements_collection.find_one({"_id": result.inserted_id})
    return serialize_announcement(inserted)


@router.put("/{announcement_id}", response_model=Dict[str, Any])
def update_announcement(
    announcement_id: str,
    title: str,
    message: str,
    expiration_date: str,
    teacher_username: str,
    start_date: Optional[str] = None,
):
    """Update an existing announcement (authenticated teachers only)."""
    require_teacher(teacher_username)

    try:
        oid = ObjectId(announcement_id)
    except Exception:
        raise HTTPException(status_code=400, detail="Invalid announcement ID")

    now = datetime.now(timezone.utc).isoformat()
    result = announcements_collection.update_one(
        {"_id": oid},
        {
            "$set": {
                "title": title,
                "message": message,
                "start_date": start_date if start_date else None,
                "expiration_date": expiration_date,
                "updated_at": now,
            }
        },
    )
    if result.matched_count == 0:
        raise HTTPException(status_code=404, detail="Announcement not found")

    updated = announcements_collection.find_one({"_id": oid})
    return serialize_announcement(updated)


@router.delete("/{announcement_id}")
def delete_announcement(announcement_id: str, teacher_username: str):
    """Delete an announcement (authenticated teachers only)."""
    require_teacher(teacher_username)

    try:
        oid = ObjectId(announcement_id)
    except Exception:
        raise HTTPException(status_code=400, detail="Invalid announcement ID")

    result = announcements_collection.delete_one({"_id": oid})
    if result.deleted_count == 0:
        raise HTTPException(status_code=404, detail="Announcement not found")

    return {"message": "Announcement deleted successfully"}
