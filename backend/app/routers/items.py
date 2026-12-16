"""Example CRUD router for the Item resource.

Mounted in app/main.py under the /api prefix, so the public paths are
/api/items, /api/items/{item_id}, etc.
"""

from fastapi import APIRouter, Depends, HTTPException, Query, Response, status
from sqlalchemy.orm import Session

from .. import models, schemas
from ..database import get_db

router = APIRouter(prefix="/items", tags=["items"])


def _get_item_or_404(db: Session, item_id: int) -> models.Item:
    item = db.get(models.Item, item_id)
    if item is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Item {item_id} not found",
        )
    return item


@router.post(
    "", response_model=schemas.ItemRead, status_code=status.HTTP_201_CREATED
)
def create_item(payload: schemas.ItemCreate, db: Session = Depends(get_db)):
    item = models.Item(**payload.model_dump())
    db.add(item)
    db.commit()
    db.refresh(item)
    return item


@router.get("", response_model=list[schemas.ItemRead])
def list_items(
    skip: int = Query(default=0, ge=0),
    limit: int = Query(default=50, ge=1, le=200),
    db: Session = Depends(get_db),
):
    return (
        db.query(models.Item)
        .order_by(models.Item.id.desc())
        .offset(skip)
        .limit(limit)
        .all()
    )


@router.get("/{item_id}", response_model=schemas.ItemRead)
def get_item(item_id: int, db: Session = Depends(get_db)):
    return _get_item_or_404(db, item_id)


@router.put("/{item_id}", response_model=schemas.ItemRead)
def replace_item(
    item_id: int,
    payload: schemas.ItemUpdate,
    db: Session = Depends(get_db),
):
    item = _get_item_or_404(db, item_id)
    for field, value in payload.model_dump().items():
        setattr(item, field, value)
    db.commit()
    db.refresh(item)
    return item


@router.patch("/{item_id}", response_model=schemas.ItemRead)
def patch_item(
    item_id: int,
    payload: schemas.ItemPatch,
    db: Session = Depends(get_db),
):
    item = _get_item_or_404(db, item_id)
    # exclude_unset: only fields the client actually sent are applied,
    # so PATCH {"is_done": true} does not wipe name/description.
    for field, value in payload.model_dump(exclude_unset=True).items():
        setattr(item, field, value)
    db.commit()
    db.refresh(item)
    return item


@router.delete("/{item_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_item(item_id: int, db: Session = Depends(get_db)):
    item = _get_item_or_404(db, item_id)
    db.delete(item)
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)
