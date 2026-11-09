"""Bounded reader-facing recent species, separate from the latest acoustic event."""

from dataclasses import replace

from backyard_birds.fixture import BackyardDay, Bird
from backyard_birds.presentation import recent_time

MAX_RECENT_SPECIES = 5


def recent_species(birds: tuple[Bird, ...], limit: int = MAX_RECENT_SPECIES, *,
                   exclude: str | None = None) -> tuple[Bird, ...]:
    """Most recent consecutive run per species; never merge across another species."""
    runs: list[Bird] = []
    for bird in birds:
        if runs and runs[-1].scientific_name == bird.scientific_name:
            previous = runs[-1]
            runs[-1] = replace(previous, first_detail=bird.first_detail or bird.detail,
                               event_count=previous.event_count + bird.event_count)
        else:
            runs.append(bird)
    seen = {exclude}
    result = []
    for bird in runs:
        if bird.scientific_name in seen:
            continue
        seen.add(bird.scientific_name)
        result.append(bird)
        if len(result) == limit:
            break
    return tuple(result)


def observation_label(bird: Bird) -> str:
    """AM/PM span plus acoustic event count, without date/zone or individual-bird claims."""
    end = recent_time(bird.detail)
    if bird.event_count <= 1:
        return end
    start = recent_time(bird.first_detail or bird.detail)
    if start != end and "unavailable" not in start and "unavailable" not in end:
        if start.split()[-1] == end.split()[-1]:
            start = start.split()[0]
        end = f"{start}–{end}"
    return f"{end} ×{bird.event_count}"


def last_heard_label(bird: Bird) -> str:
    """Main observation date/span/count, without timezone abbreviations."""
    start = recent_time(bird.first_detail or bird.detail)
    end = recent_time(bird.detail)
    if end == "Time unavailable":
        return end
    start_prefix = (bird.first_detail or bird.detail).partition(start)[0]
    end_prefix = bird.detail.partition(end)[0]
    if bird.event_count <= 1:
        return f"{end_prefix}{end}"
    if start_prefix == end_prefix:
        return f"{end_prefix}{observation_label(bird)}"
    # Preserve both dates when a run crosses midnight; stored instants remain unchanged.
    return f"{start_prefix}{start}–{end_prefix}{end} ×{bird.event_count}"


def earlier_species(day: BackyardDay, limit: int = MAX_RECENT_SPECIES) -> tuple[Bird, ...]:
    """Next distinct species in event order, excluding the main portrait's bird."""
    return recent_species(day.recent, limit, exclude=day.featured.scientific_name)
