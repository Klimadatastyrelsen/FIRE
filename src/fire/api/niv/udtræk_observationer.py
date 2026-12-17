"""
Funktionalitet til `fire niv udtræk-observationer`

"""

import pathlib
import datetime as dt
from typing import (
    Any,
    Callable,
    Iterable,
    Iterator,
    List,
    Mapping,
    Set,
    Tuple,
    Union,
)
from functools import partial

import fiona
import shapely

from fire.srid import SRID
from fire.api.model import (
    Punkt,
    ObservationstypeID,
    Observation,
    GeometriskKoteforskel,
    TrigonometriskKoteforskel,
    Geometry,
)
from fire.api.niv.datatyper import (
    NivMetode,
    Nøjagtighed,
)
from fire.api.niv.kriterier import (
    EMPIRISK_SPREDNING,
    mildeste_kvalitetskrav,
)


# Typer til annotation
NivellementObservation = Union[GeometriskKoteforskel, TrigonometriskKoteforskel]
ResultatSæt = Set[NivellementObservation]
ObservationstypeIDType = int
Spredning = float
Spredninger = Mapping[ObservationstypeIDType, Spredning]

OBSKLASSE = {
    NivMetode.MGL: GeometriskKoteforskel,
    NivMetode.MTL: TrigonometriskKoteforskel,
}
"Oversætter mellem nivellementsmetode og observationsklasse."


def timestamp() -> str:
    return dt.datetime.now().isoformat()[:19].replace(":", "")


def brug_alle_på_alle(
    operationer: Iterable[Callable], objekter: Iterable[Any]
) -> Iterator[Any]:
    """
    Udfør hver operation på hvert objekt og returnér resultaterne.

    """
    return (
        resultat
        for operation in operationer
        for objekt in objekter
        for resultat in operation(objekt)
    )


def filterkriterier(nøjagtigheder: Iterable[Nøjagtighed]) -> Spredninger:
    """
    Returnerer en dictionary med en spredning for hver
    kombination af nivellementsmetode og valgte nøjagtigheder.

    """
    krav = partial(
        mildeste_kvalitetskrav,
        nøjagtigheder=nøjagtigheder,
        mapping=EMPIRISK_SPREDNING,
    )
    return {
        ObservationstypeID.geometrisk_koteforskel: krav(metoder=[NivMetode.MGL]),
        ObservationstypeID.trigonometrisk_koteforskel: krav(metoder=[NivMetode.MTL]),
    }


def klargør_geometrifiler(geometrifiler: Iterable[str]) -> List[Geometry]:
    """
    Returnerer samlet liste med hvert lag i hver fil.

    Hver geometrifil kan have flere features eller lag.

    Åbn og konvertér indhold af geometrifiler.

    """
    klargjorte_geometrier: List[Geometry] = []
    for filnavn in geometrifiler:
        geometri_data = fiona.open(filnavn)

        # Validér
        crs = geometri_data.crs.get("init")
        if crs.upper() != SRID.WGS84:
            continue

        # Konvertér indhold til shapely-objekter
        # Gentagne punkter fjernes på forhånd da det er en tydelig fejl
        delgeometrier = [
            shapely.remove_repeated_points(
                shapely.geometry.shape(delgeometri.get("geometry")), 0
            )
            for delgeometri in geometri_data
        ]

        # Andre fejl, såsom "selvskærende" polygoner fanges her
        for dg in delgeometrier:
            if not dg.is_valid:
                årsag = shapely.is_valid_reason(dg)
                raise ValueError(f"Geometrien er ugyldig. Mulig årsag: {årsag}")

        # Opret Geometry-instanser
        klargjorte_geometrier.extend([Geometry(dgb.wkt) for dgb in delgeometrier])
        geometri_data.close()

    return klargjorte_geometrier


def søgefunktioner_med_valgte_metoder(
    forberedt_søgefunktion: Callable, metoder: List[NivMetode]
) -> Iterator[Callable]:
    """Returnerer en søgefunktion med fastsatte argumenter for hver metode."""
    return (
        partial(forberedt_søgefunktion, observationsklasse=OBSKLASSE[metode])
        for metode in metoder
    )


def observationer_inden_for_spredning(
    resultatsæt: ResultatSæt, spredninger: Spredninger
) -> Iterator[NivellementObservation]:
    return (
        observation
        for observation in list(resultatsæt)
        if observation.spredning_afstand <= spredninger[observation.observationstypeid]
    )


def filtrer_præcisionsnivellement(
    observationer: list[Observation], præcisionsnivellement: int
) -> list[GeometriskKoteforskel]:
    """Filtrer observationer på præcisionsnivellement hvis de er af typen GeometriskKoteforskel"""
    return [
        o
        for o in observationer
        if isinstance(o, GeometriskKoteforskel)
        and o.præcisionsnivellement == præcisionsnivellement
    ]
