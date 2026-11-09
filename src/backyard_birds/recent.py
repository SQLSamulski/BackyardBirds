"""Bounded reader-facing recent species, separate from the latest acoustic event."""

from backyard_birds.fixture import BackyardDay, Bird


def earlier_species(day: BackyardDay, limit: int = 3) -> tuple[Bird, ...]:
    """Next distinct species in event order, excluding the main portrait's bird."""
    seen = {day.featured.scientific_name}
    result = []
    for bird in day.recent:
        if bird.scientific_name in seen:
            continue
        seen.add(bird.scientific_name)
        result.append(bird)
        if len(result) == limit:
            break
    return tuple(result)
