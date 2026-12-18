"""Installation edits are targeted, idempotent and guarded before production writes."""

from backyard_birds.browser_install import patch_music_package, patch_script_blocks


def test_phone_watch_and_unrelated_source_remain_intact():
    source = """unrelated:
  # KEEP EXACTLY
  alias: Unrelated
  sequence: []
office_portal_bird_observation:
  sequence:
    - action: mqtt.publish
      data: {topic: birds}
    - action: esphome.ks_office_portal_open_url
      data: {url: 'http://example/legacy'}
    - delay: '00:00:30'
backyard_birds_send_detection_alert:
  sequence:
    - action: notify.example_phone
      data: {message: '{{ bird }}'}
    - action: script.turn_on
      target: {entity_id: script.office_portal_bird_observation}
      data:
        variables: {observed: '{{ observed }}', detection_id: '{{ detection_id }}'}
trailing:
  sequence: []
"""
    result = patch_script_blocks(source)
    assert result.startswith(source[:source.index('office_portal_bird_observation:')])
    assert result.endswith('trailing:\n  sequence: []\n')
    assert 'notify.example_phone' in result
    assert "'00:00:30'" in result
    assert result.count('script.music_room_display_bird_observation') == 1
    assert patch_script_blocks(result) == result


def test_music_camera_guard_is_preserved_and_extended():
    source = """script:
  music_room_display_restore_content:
    sequence:
      - condition: template
        value_template: "{{ not is_state('script.music_room_display_camera_snapshot','on') }}"
      - action: example.unchanged
"""
    result = patch_music_package(source)
    assert 'music_room_display_bird_alert_active' in result
    assert 'music_room_display_camera_snapshot' in result
    assert 'after_camera' in result
    assert 'example.unchanged' in result
    assert patch_music_package(result) == result
