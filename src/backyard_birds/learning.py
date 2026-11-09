"""Curated species identity → authoritative learn/listen page, without copying audio."""

# Scientific names, not loosely matched display names. Sources/rights in M6A_DELIVERY.md.
CORNELL_SPECIES = {
    "Anas crecca": "Green-winged_Teal",
    "Cyanocitta cristata": "Blue_Jay",
    "Corvus brachyrhynchos": "American_Crow",
    "Corvus ossifragus": "Fish_Crow",
    "Colaptes auratus": "Northern_Flicker",
    "Thryothorus ludovicianus": "Carolina_Wren",
    "Melanerpes carolinus": "Red-bellied_Woodpecker",
    "Pipilo erythrophthalmus": "Eastern_Towhee",
    "Dryobates pubescens": "Downy_Woodpecker",
    "Picoides pubescens": "Downy_Woodpecker",
    "Zonotrichia albicollis": "White-throated_Sparrow",
    "Sphyrapicus varius": "Yellow-bellied_Sapsucker",
}
PREFIX = "https://www.allaboutbirds.org/guide/"


def learn_target(scientific_name: str, detection_fallback: str) -> str:
    slug = CORNELL_SPECIES.get(scientific_name)
    return f"{PREFIX}{slug}/sounds" if slug else detection_fallback


def backyard_qr_title(target: str) -> str:
    return "Learn & Listen" if target.startswith(PREFIX) else "Detection Details"
