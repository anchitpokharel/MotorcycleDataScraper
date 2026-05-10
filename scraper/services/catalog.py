from __future__ import annotations

from dataclasses import dataclass
import re


@dataclass(frozen=True)
class ManufacturerSource:
    name: str
    usa_url: str
    aliases: tuple[str, ...] = ()

    @property
    def search_domain(self) -> str:
        return self.usa_url.replace("https://", "").replace("http://", "").split("/")[0]


MANUFACTURER_SOURCES = [
    ManufacturerSource("AJP", "https://www.ajp-usa.com/", ("ajp usa",)),
    ManufacturerSource("Aprilia", "https://www.aprilia.com/us_EN/", ("aprilia usa",)),
    ManufacturerSource("BMW", "https://www.bmwmotorcycles.com/", ("bmw motorrad", "bmw motorcycles")),
    ManufacturerSource("CFMOTO", "https://cfmotousa.com/", ("cf moto",)),
    ManufacturerSource("Ducati", "https://www.ducati.com/us/en/home", ()),
    ManufacturerSource("GasGas", "https://www.gasgas.com/en-us.html", ("gas gas",)),
    ManufacturerSource("Harley-Davidson", "https://www.harley-davidson.com/us/en/index.html", ("harley",)),
    ManufacturerSource("Honda", "https://powersports.honda.com/motorcycle", ("honda powersports",)),
    ManufacturerSource("Husqvarna", "https://www.husqvarna-motorcycles.com/en-us.html", ("husqvarna motorcycles",)),
    ManufacturerSource("Indian", "https://www.indianmotorcycle.com/en-us/", ("indian motorcycle",)),
    ManufacturerSource("Kawasaki", "https://www.kawasaki.com/en-us/", ("kawasaki motorcycles",)),
    ManufacturerSource("KTM", "https://www.ktm.com/en-us.html", ("ktm motorcycles",)),
    ManufacturerSource("Moto Guzzi", "https://www.motoguzzi.com/us_EN/", ("moto guzzi usa",)),
    ManufacturerSource("Royal Enfield", "https://www.royalenfield.com/us/en/home/", ("royal-enfield",)),
    ManufacturerSource("Suzuki", "https://suzukicycles.com/", ("suzuki motorcycles",)),
    ManufacturerSource("Triumph", "https://www.triumphmotorcycles.com/", ("triumph motorcycles",)),
    ManufacturerSource("Yamaha", "https://www.yamahamotorsports.com/", ("yamaha motorcycles", "yamaha motor")),
    ManufacturerSource("Zero", "https://zeromotorcycles.com/", ("zero motorcycles",)),
]


def infer_manufacturer(query: str) -> ManufacturerSource | None:
    normalized = _normalize(query)
    for source in MANUFACTURER_SOURCES:
        names = (source.name, *source.aliases)
        for name in names:
            if re.search(rf"\b{re.escape(_normalize(name))}\b", normalized):
                return source
    return None


def manufacturer_url_for_name(name: str) -> str:
    normalized = _normalize(name).replace(" popular", "")
    for source in MANUFACTURER_SOURCES:
        names = (source.name, *source.aliases)
        if any(_normalize(candidate) == normalized for candidate in names):
            return source.usa_url
    return ""


def _normalize(value: str) -> str:
    return re.sub(r"[^a-z0-9]+", " ", value.lower()).strip()
