from fastapi import APIRouter, Depends, Query, Request

from app.models.utilisateur.Utilisateur import Utilisateur
from app.models.vol.VolSchema import VolOut
from app.utils.auth import get_current_utilisateur
from app.utils.dependencies import recommandation_service, recommandation_b_service
from app.utils.limiter import limiter
from app.models.recommandation.RecommandationSchema import RecommandationOut
class RecommandationController:
    def __init__(self):
        self.router = APIRouter(
            prefix="/recommandations",
            tags=["Recommandations"],
        )
        self._register_routes()

    def _register_routes(self):
        @limiter.limit("30/minute")
        def accueil(
            request: Request,
            limite: int = Query(6, ge=1, le=12),
            aller_retour: bool = Query(True),
            approche: str = Query("A", pattern="^(A|B)$"),
            utilisateur: Utilisateur = Depends(get_current_utilisateur),
        ):
            # A = accueil d'origine (inchangé) ; B = groupes k-prototypes
            service = recommandation_b_service if approche == "B" else recommandation_service
            recommandations = service.recommander_accueil(
                utilisateur.id, limite, aller_retour
            )
            return [r.to_public_dict() for r in recommandations]

        self.router.add_api_route(
            "", accueil, methods=["GET"],
            response_model=list[RecommandationOut],
        )


ctrl = RecommandationController()
