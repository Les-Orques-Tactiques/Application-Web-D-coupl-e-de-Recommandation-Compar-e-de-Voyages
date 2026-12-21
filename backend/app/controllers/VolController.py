from datetime import date
from typing import Optional
from uuid import UUID

from fastapi import APIRouter, Depends, Query, Request

from app.models.recherche.RechercheSchema import RechercheVolsIn
from app.models.reservation.ReservationSchema import ReservationOut
from app.models.utilisateur.Utilisateur import Utilisateur
from app.models.vol.VolSchema import DatesDisponiblesOut, VolOut
from app.utils.auth import get_current_utilisateur
from app.utils.dependencies import recherche_service, reservation_service, vol_service
from app.utils.limiter import limiter


class VolController:

    def __init__(self):
        self.router = APIRouter(prefix="/vols", tags=["Vols"])
        self.vol_service = vol_service
        self.recherche_service = recherche_service
        self.reservation_service = reservation_service
        self._register_routes()

    def _register_routes(self):

        @limiter.limit("30/minute")
        def rechercher_vols(
            request: Request,
            payload: RechercheVolsIn,
            utilisateur: Utilisateur = Depends(get_current_utilisateur),
        ):
            # model_dump() SANS exclude_unset : les défauts du schéma (aller_retour,
            # tolérance, tri) doivent être transmis. La recherche est aussi enregistrée
            # dans l'historique de l'utilisateur.
            vols = self.recherche_service.rechercher(utilisateur.id, payload.model_dump())
            return [v.to_public_dict() for v in vols]

        @limiter.limit("60/minute")
        def lister_compagnies(
            request: Request,
            utilisateur: Utilisateur = Depends(get_current_utilisateur),
        ):
            return self.vol_service.lister_compagnies()

        @limiter.limit("60/minute")
        def lire_vol(
            request: Request,
            vol_id: UUID,
            utilisateur: Utilisateur = Depends(get_current_utilisateur),
        ):
            return self.vol_service.lire(vol_id).to_public_dict()

        @limiter.limit("60/minute")
        def lister_dates_disponibles(
            request: Request,
            origine: str = Query(..., min_length=3, max_length=3),
            destination: str = Query(..., min_length=3, max_length=3),
            aller_retour: bool = True,
            date_depart: Optional[date] = None,
            utilisateur: Utilisateur = Depends(get_current_utilisateur),
        ):
            # Alimente le calendrier du formulaire : seuls les jours qui ont au moins un vol
            # (route + type de trajet) sont sélectionnables. Les dates retour
            # renvoyées couvrent toute la liaison, quel que soit le mois de l'aller.
            departs, retours = self.vol_service.lister_dates_disponibles(
                origine, destination, aller_retour, date_depart
            )
            return DatesDisponiblesOut(departs=departs, retours=retours)

        # Appelée au clic sur « Réserver ». Limite basse : chaque appel peut coûter une
        # requête au fournisseur. VolIntrouvableError et LienReservationIndisponibleError
        # (404), ServiceExterneError (502) sont traitées par les handlers globaux.
        @limiter.limit("20/minute")
        def obtenir_reservation(
            request: Request,
            vol_id: UUID,
            utilisateur: Utilisateur = Depends(get_current_utilisateur),
        ):
            return self.reservation_service.obtenir_liens(utilisateur.id, vol_id)

        self.router.add_api_route("/recherche", rechercher_vols, methods=["POST"],
            response_model=list[VolOut])
        # AVANT "/{vol_id}" : sinon FastAPI prendrait "compagnies" pour un id
        self.router.add_api_route("/compagnies", lister_compagnies, methods=["GET"],
            response_model=list[str])
        self.router.add_api_route("/dates-disponibles", lister_dates_disponibles, methods=["GET"],
            response_model=DatesDisponiblesOut)
        self.router.add_api_route("/{vol_id}", lire_vol, methods=["GET"],
            response_model=VolOut)
        self.router.add_api_route("/{vol_id}/reservation", obtenir_reservation, methods=["POST"],
            response_model=ReservationOut)


ctrl = VolController()
