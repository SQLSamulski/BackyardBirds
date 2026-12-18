"""Reversible, explicit HA installation. Does not restart HA or enable notifications."""

import argparse
import copy
import io
import re
import shutil
from datetime import UTC, datetime
from pathlib import Path


def yaml_codec():
    from ruamel.yaml import YAML

    codec = YAML()
    codec.preserve_quotes = True
    codec.width = 1000
    return codec


def patch_script_blocks(text: str) -> str:
    """Only two named script blocks change; all unrelated source bytes are retained."""
    codec = yaml_codec()
    for name in ('office_portal_bird_observation', 'backyard_birds_send_detection_alert'):
        match = re.search(r'(?ms)^' + name + r':\r?\n.*?(?=^[^\s#]|\Z)', text)
        if not match:
            raise ValueError('Expected existing script is absent: ' + name)
        mapping = codec.load(match[0])
        config = mapping[name]
        if name == 'office_portal_bird_observation':
            replaced = 0
            for action in config['sequence']:
                if action.get('action') == 'esphome.ks_office_portal_open_url':
                    action.clear()
                    action.update({'action': 'script.field_guide_office_observation_page',
                                   'data': {'detection_id': '{{ detection_id }}'}})
                    replaced += 1
                elif action.get('action') == 'script.field_guide_office_observation_page':
                    replaced += 1
            if replaced != 1:
                raise ValueError('Expected exactly one Office page action')
        else:
            office = [a for a in config['sequence'] if a.get('target', {}).get('entity_id')
                      == 'script.office_portal_bird_observation']
            if len(office) != 1:
                raise ValueError('Expected exactly one existing Office notification dispatch')
            if not any(a.get('target', {}).get('entity_id')
                       == 'script.music_room_display_bird_observation'
                       for a in config['sequence']):
                music = copy.deepcopy(office[0])
                music['target']['entity_id'] = 'script.music_room_display_bird_observation'
                config['sequence'].append(music)
        output = io.StringIO()
        codec.dump(mapping, output)
        text = text[:match.start()] + output.getvalue() + text[match.end():]
    return text


def patch_music_package(text: str) -> str:
    codec = yaml_codec()
    document = codec.load(text)
    first = document['script']['music_room_display_restore_content']['sequence'][0]
    if first.get('condition') != 'template' or 'camera_snapshot' not in first['value_template']:
        raise ValueError('Unexpected music restore guard; manual review required')
    first['value_template'] = (
        "{{ is_state('switch.frame_screen','on') and "
        "((after_camera | default(false) | bool) or "
        "(not is_state('script.music_room_display_camera_snapshot','on') and "
        "not is_state('input_boolean.music_room_display_bird_alert_active','on'))) }}")
    output = io.StringIO()
    codec.dump(document, output)
    return output.getvalue()


def install(root: Path, package: Path, renderer_origin: str, ha_origin: str,
            fully_device_id: str, audio_hook_id: str, *, apply: bool = False) -> dict:
    from backyard_birds.browser_service import origin

    renderer_origin, ha_origin = origin(renderer_origin), origin(ha_origin)
    if re.fullmatch(r'[A-Za-z0-9_-]{20,128}', audio_hook_id) is None:
        raise ValueError('Use a randomly generated scoped audio webhook ID')
    scripts = root / 'scripts.yaml'
    music = root / 'packages/music_room_display_music.yaml'
    changed_scripts = patch_script_blocks(scripts.read_text('utf-8'))
    changed_music = patch_music_package(music.read_text('utf-8'))
    report = {'apply': apply, 'scripts': ['office_portal_bird_observation',
                                        'backyard_birds_send_detection_alert'],
              'phone_watch_actions_preserved': True, 'notifications_enabled': False}
    if not apply:
        return report
    backup = root / 'backups' / ('bird-display-' + datetime.now(UTC).strftime('%Y%m%dT%H%M%SZ'))
    backup.mkdir(parents=True, exist_ok=False)
    targets = [scripts, music, root / 'packages/field_guide_browser_preview.yaml',
               root / 'packages/field_guide_browser_displays.yaml', root / 'packages/secrets.yaml']
    for path in targets:
        if path.is_file():
            shutil.copyfile(path, backup / path.name)
    codec = yaml_codec()
    secrets_path = root / 'packages/secrets.yaml'
    secrets = codec.load(secrets_path.read_text('utf-8')) if secrets_path.exists() else {}
    secrets.update({'bird_display_origin': renderer_origin,
                    'bird_display_health_url': renderer_origin + '/healthz',
                    'bird_display_prepare_url': renderer_origin +
                    '/api/observations/{{ detection_id | int }}/prepare'
                    '?orientation={{ orientation | urlencode }}',
                    'bird_display_office_fallback_url': (
                        ha_origin + '/office-bird-observation/latest'),
                    'bird_display_music_fully_device_id': fully_device_id,
                    'bird_display_audio_webhook': audio_hook_id})
    output = io.StringIO()
    codec.dump(secrets, output)
    replacements = {scripts: changed_scripts, music: changed_music,
                    secrets_path: output.getvalue(),
                    root / 'packages/field_guide_browser_displays.yaml': package.read_text('utf-8')}
    for target, value in replacements.items():
        temporary = target.with_suffix(target.suffix + '.bird-new')
        temporary.write_text(value, encoding='utf-8')
        temporary.replace(target)
    old_preview = root / 'packages/field_guide_browser_preview.yaml'
    if old_preview.is_file():
        old_preview.unlink()  # Exact backed-up file; prevents duplicate helper/script definitions.
    report['backup'] = str(backup)
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--ha-config', type=Path, required=True)
    parser.add_argument('--package', type=Path, required=True)
    parser.add_argument('--renderer-origin', required=True)
    parser.add_argument('--ha-origin', required=True)
    parser.add_argument('--fully-device-id', required=True)
    parser.add_argument('--audio-webhook-id-file', type=Path, required=True)
    parser.add_argument('--apply', action='store_true')
    args = parser.parse_args()
    report = install(args.ha_config, args.package, args.renderer_origin, args.ha_origin,
                     args.fully_device_id, args.audio_webhook_id_file.read_text().strip(),
                     apply=args.apply)
    print('HA installation ' + ('written; backup saved at ' + report['backup'] if args.apply
                               else 'validated (dry run); no changes made'))


if __name__ == '__main__':
    main()
