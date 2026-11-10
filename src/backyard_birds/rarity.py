"""Separate backyard frequency from BirdNET-Go's location-based species rating."""

from backyard_birds.fixture import BackyardDay


def rare_species(day: BackyardDay) -> set[str]:
    """The exact distinct species counted by the Rare · 24h header card."""
    return set() if day.stale else {bird.scientific_name for bird in day.rare}


def species_rarity_label(day: BackyardDay) -> str:
    ratings = {"very_common": "Very common", "common": "Common", "uncommon": "Uncommon",
               "rare": "Rare", "very_rare": "Very rare"}
    rating = ratings.get(day.species_rarity) if not day.stale else None
    return f"BirdNET rarity: {rating}" if rating else "BirdNET rarity: unavailable"
