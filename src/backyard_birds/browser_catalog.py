"""Copy explicitly selected cached color studies into a separate read-only service catalog."""

import argparse
import json
import shutil
from pathlib import Path

from backyard_birds.art_plate import ART_STYLE, PlateCatalog


def copy_studies(source: Path, destination: Path, *, allow_unreviewed: bool = False) -> int:
    if not allow_unreviewed:
        raise ValueError('Explicitly authorize cached unreviewed studies; this never approves them')
    source, destination = source.resolve(), destination.resolve()
    if source == destination or source in destination.parents or destination in source.parents:
        raise ValueError('Use a separate catalog; never modify the source library')
    selected = {}
    for path in sorted(source.glob('*/candidates/*/candidate.json')):
        value = json.loads(path.read_text('utf-8'))
        if (value.get('status') == 'rejected'
                or value.get('generation', {}).get('prompt_version') != ART_STYLE):
            continue
        name = value['scientific_name']
        previous = selected.get(name)
        if previous is None or value.get('created_at', '') > previous[0]:
            selected[name] = (value.get('created_at', ''), path)
    manifest = {}
    for name, (_, path) in selected.items():
        checked = PlateCatalog.preview(name, path)
        if checked is None:
            raise ValueError('Cached study failed identity/hash/color validation: ' + name)
        checked.image.close()
        relative = path.relative_to(source)
        target = destination / relative.parent
        target.mkdir(parents=True, exist_ok=True)
        for filename in ('candidate.json', 'generated.original', 'display-1bit.png'):
            shutil.copyfile(path.parent / filename, target / filename)
        manifest[name] = relative.as_posix()
    if not manifest:
        raise ValueError('No usable cached color studies')
    (destination / 'browser-selections.json').write_text(json.dumps(manifest, indent=2), 'utf-8')
    return len(manifest)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source', type=Path, required=True)
    parser.add_argument('--destination', type=Path, required=True)
    parser.add_argument('--include-cached-unreviewed-studies', action='store_true')
    args = parser.parse_args()
    count = copy_studies(args.source, args.destination,
                        allow_unreviewed=args.include_cached_unreviewed_studies)
    print(f'Copied {count} hash-checked cached studies; source/review status unchanged.')


if __name__ == '__main__':
    main()
