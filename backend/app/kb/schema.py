from datetime import date
from typing import Literal

from pydantic import BaseModel, Field, HttpUrl, model_validator

# The only values allowed. A typo becomes a clear error instead of a silent bug.
City = Literal["tangier", "chefchaouen", "fes", "rabat-sale", "el-jadida", "marrakech"]
Activity = Literal["histoire_monuments", "gastronomie", "artisanat",
                   "nature", "spiritualite", "culture_festivals"]
Profile = Literal["famille", "couple", "aventurier", "passionne_histoire"]


class Source(BaseModel):
    id: str = Field(pattern=r"^S\d+$")   # S1, S2, ... nothing else
    title: str
    url: HttpUrl                          # must be a real web address


class CardMeta(BaseModel):
    """Everything between the --- lines of a card."""
    id: str = Field(pattern=r"^[a-z0-9-]+$")      # lowercase, digits, hyphens
    name: str
    city: City
    activities: list[Activity] = Field(min_length=1)
    profiles: list[Profile] = Field(min_length=1)
    latitude: float = Field(ge=20.5, le=36)       # inside Morocco
    longitude: float = Field(ge=-17.5, le=-1)
    preview: str = Field(min_length=10, max_length=160)
    leads_to: str | None = None
    bridge: str | None = None
    image: str | None = None
    image_credit: str | None = None
    image_license: str | None = None
    image_source: HttpUrl | None = None            # the photo's Wikimedia Commons file page (session 9)
    sources: list[Source] = Field(min_length=1)
    last_verified: date

    @model_validator(mode="after")
    def check_field_pairs(self):
        # Some fields only make sense together.
        if self.leads_to and not self.bridge:
            raise ValueError("leads_to needs a bridge sentence")
        # Image policy (2026-12-03): free licenses only, attribution shown, so a photo always comes with
        # its author, its license and the page it comes from.
        if self.image and not (self.image_credit and self.image_license and self.image_source):
            raise ValueError("image needs image_credit, image_license and image_source")
        return self


class Card(BaseModel):
    """A full card: metadata plus the text of each ## section."""
    meta: CardMeta
    sections: dict[str, str]   # e.g. {"Faits": "...", "Légendes": "...", "Infos pratiques": "..."}