"""CRUD router for the Note resource (demo table).

Mounted in app/main.py under the /api prefix: /api/notes
"""

from fastapi import APIRouter, Depends, HTTPException, Response, status
from sqlalchemy.orm import Session

from .. import models, schemas
from ..database import get_db

router = APIRouter(prefix="/notes", tags=["notes"])


@router.post(
    "", response_model=schemas.NoteRead, status_code=status.HTTP_201_CREATED
)
def create_note(payload: schemas.NoteCreate, db: Session = Depends(get_db)):
    note = models.Note(**payload.model_dump())
    db.add(note)
    db.commit()
    db.refresh(note)
    return note


@router.get("", response_model=list[schemas.NoteRead])
def list_notes(db: Session = Depends(get_db)):
    return db.query(models.Note).order_by(models.Note.id.desc()).all()


@router.delete("/{note_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_note(note_id: int, db: Session = Depends(get_db)):
    note = db.get(models.Note, note_id)
    if note is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Note {note_id} not found",
        )
    db.delete(note)
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)
