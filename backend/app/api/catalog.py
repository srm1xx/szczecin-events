from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.db import get_db
from app.models import Category, Venue
from app.schemas.event import CategoryOut, VenueOut

router = APIRouter(tags=["catalog"])


@router.get("/meta")
def meta() -> dict:
    settings = get_settings()
    return {"city": settings.city, "scrape_interval_hours": settings.scrape_interval_hours}


@router.get("/categories", response_model=list[CategoryOut])
def list_categories(db: Session = Depends(get_db)) -> list[Category]:
    return list(db.scalars(select(Category).order_by(Category.name_pl)))


@router.get("/venues", response_model=list[VenueOut])
def list_venues(db: Session = Depends(get_db)) -> list[Venue]:
    return list(db.scalars(select(Venue).order_by(Venue.name)))
