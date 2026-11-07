"""Scaffold sanity check. Milestone M1 will add the real CLI renderer."""

from backyard_birds.config import SCREEN_MODE, SCREEN_SIZE


def main() -> None:
    """Report scaffold status without needing any external services."""
    width, height = SCREEN_SIZE
    print(
        f"BackyardBirds scaffold ready: {width}x{height} monochrome ({SCREEN_MODE}). "
        "Next: implement docs/CODEX_FIRST_TASK.md"
    )


if __name__ == "__main__":
    main()
