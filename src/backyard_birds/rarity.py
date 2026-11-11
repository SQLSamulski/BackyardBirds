"""Separate backyard frequency from BirdNET-Go's location-based species rating."""

from backyard_birds.fixture import BackyardDay

NOTABLE = frozenset({"rare", "very_rare"})


def marker_status(day: BackyardDay, scientific_name: str) -> str | None:
    status = day.species_ratings.get(scientific_name) if not day.stale else None
    return status if status in NOTABLE else None


def rating_label(day: BackyardDay, scientific_name: str) -> str | None:
    status = day.species_ratings.get(scientific_name) if not day.stale else None
    return status.replace("_", " ").capitalize() if status in NOTABLE else None


def notable_species(day: BackyardDay) -> set[str]:
    """Location/date-validated BirdNET ratings; never substitute yard frequency."""
    return set() if day.stale else {
        name for name, rating in day.species_ratings.items() if rating in NOTABLE}


def notable_count(day: BackyardDay) -> str:
    observed = {row.bird.scientific_name for row in (
        day.clock_activity_species if day.clock_activity_species is not None
        else day.activity_species)}
    if day.stale:
        return "—"
    count = len(rare_species(day))
    complete = observed <= day.species_ratings.keys() and bool(observed or day.species == 0)
    return str(count) if complete else f"{count}+" if count else "—"


def rare_species(day: BackyardDay) -> set[str]:
    """The exact distinct species counted by the Rare · 24h header card."""
    observed = {row.bird.scientific_name for row in (
        day.clock_activity_species if day.clock_activity_species is not None
        else day.activity_species)}
    return notable_species(day) & observed


def species_rarity_label(day: BackyardDay) -> str:
    ratings = {"very_common": "Very common", "common": "Common", "uncommon": "Uncommon",
               "rare": "Rare", "very_rare": "Very rare"}
    rating = ratings.get(day.species_rarity) if not day.stale else None
    return f"BirdNET rarity: {rating}" if rating else "BirdNET rarity: unavailable"
