# app/models/reservation/ReservationSchema.py
from datetime import datetime
from typing import Optional
from uuid import UUID

from pydantic import BaseModel, ConfigDict


class LienReservationOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    url: str
    fournisseur: str


class ReservationOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    vol_id: UUID
    liens: list[LienReservationOut]
    obtenus_le: Optional[datetime] = None
