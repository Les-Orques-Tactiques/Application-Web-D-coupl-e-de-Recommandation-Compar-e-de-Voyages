from pydantic import Field

from app.models.vol.VolSchema import VolOut


class RecommandationOut(VolOut):
    rang: int = Field(ge=1)
    score: float = Field(ge=0, le=1)   # 1 / (1 + distance euclidienne), ou score pondéré de l'accueil
    explication: str | None = None