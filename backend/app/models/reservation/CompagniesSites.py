# app/models/reservation/CompagniesSites.py
"""Sites officiels des compagnies : lien de repli de la réservation.

Ignav n'a pas toujours de page de réservation précise (identifiant expiré, quota atteint,
panne). Un vol affiché doit pourtant toujours mener vers sa compagnie : on renvoie alors
son site officiel, avec exact=False pour que l'interface dise à la personne de y retrouver
son vol.
"""
from urllib.parse import quote_plus

from app.models.reservation.Reservation import InfosReservation, LienReservation

# Code IATA de la compagnie (celui de segments_vol.code_compagnie) -> site officiel
SITES_COMPAGNIES: dict[str, str] = {
    "A3": "https://en.aegeanair.com",
    "AA": "https://www.aa.com",
    "AC": "https://www.aircanada.com",
    "AF": "https://www.airfrance.fr",
    "AH": "https://www.airalgerie.dz",
    "AT": "https://www.royalairmaroc.com",
    "AV": "https://www.avianca.com",
    "AW": "https://www.africaworldairlines.com.gh",
    "AY": "https://www.finnair.com",
    "AZ": "https://www.ita-airways.com",
    "B6": "https://www.jetblue.com",
    "BA": "https://www.britishairways.com",
    "BJ": "https://www.nouvelair.com",
    "CZ": "https://www.csair.com",
    "DE": "https://www.condor.com",
    "DL": "https://www.delta.com",
    "EI": "https://www.aerlingus.com",
    "EK": "https://www.emirates.com",
    "ET": "https://www.ethiopianairlines.com",
    "EY": "https://www.etihad.com",
    "FI": "https://www.icelandair.com",
    "GF": "https://www.gulfair.com",
    "GQ": "https://www.skyexpress.gr",
    "HC": "https://www.flyairsenegal.com",
    "HF": "https://www.aircotedivoire.com",
    "IB": "https://www.iberia.com",
    "JL": "https://www.jal.co.jp",
    "JU": "https://www.airserbia.com",
    "KE": "https://www.koreanair.com",
    "KL": "https://www.klm.fr",
    "KQ": "https://www.kenya-airways.com",
    "LA": "https://www.latamairlines.com",
    "LG": "https://www.luxair.lu",
    "LH": "https://www.lufthansa.com",
    "LO": "https://www.lot.com",
    "LX": "https://www.swiss.com",
    "MS": "https://www.egyptair.com",
    "NH": "https://www.ana.co.jp",
    "OS": "https://www.austrian.com",
    "OZ": "https://flyasiana.com",
    "PD": "https://www.flyporter.com",
    "QR": "https://www.qatarairways.com",
    "RJ": "https://www.rj.com",
    "RO": "https://www.tarom.ro",
    "SB": "https://www.aircalin.com",
    "SK": "https://www.flysas.com",
    "SN": "https://www.brusselsairlines.com",
    "SV": "https://www.saudia.com",
    "TG": "https://www.thaiairways.com",
    "TK": "https://www.turkishairlines.com",
    "TP": "https://www.flytap.com",
    "TS": "https://www.airtransat.com",
    "UA": "https://www.united.com",
    "UL": "https://www.srilankan.com",
    "UX": "https://www.aireuropa.com",
    "VF": "https://www.ajet.com",
    "VL": "https://www.lufthansa.com",
    "VY": "https://www.vueling.com",
    "WS": "https://www.westjet.com",
}


def _lien_compagnie(code: str | None, nom: str | None) -> LienReservation:
    """Site officiel de la compagnie ; à défaut, recherche de son site (jamais d'échec)."""
    nom_affiche = (nom or code or "la compagnie").strip()
    url = SITES_COMPAGNIES.get((code or "").strip().upper())
    if url is None:
        url = "https://www.google.com/search?q=" + quote_plus(f"{nom_affiche} site officiel réservation vol")
    return LienReservation(url=url, fournisseur=nom_affiche, exact=False)


def liens_compagnies(infos: InfosReservation) -> list[LienReservation]:
    """Un lien par compagnie du trajet : celle de l'aller, et celle du retour si elle diffère.

    Ne renvoie jamais une liste vide : c'est la garantie « tout vol affiché a un lien ».
    """
    trajets = [(infos.outbound_carrier_code, infos.compagnie_aller)]
    if infos.aller_retour:
        trajets.append((infos.inbound_carrier_code, infos.compagnie_retour))

    liens: list[LienReservation] = []
    vus: set[str] = set()
    for code, nom in trajets:
        if not code and not nom:
            continue
        lien = _lien_compagnie(code, nom)
        if lien.url in vus:   # même compagnie à l'aller et au retour
            continue
        vus.add(lien.url)
        liens.append(lien)

    if not liens:   # données incomplètes : ni code ni nom
        liens.append(_lien_compagnie(None, None))
    return liens
