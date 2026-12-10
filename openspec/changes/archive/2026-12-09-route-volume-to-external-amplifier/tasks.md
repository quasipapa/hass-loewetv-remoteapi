# Tasks

All tests go in a new `tests/test_volume_control.py` (licence header, docstring "Verifies openspec/specs/volume-control."), offline with `aioclient_mock`. The `GetSettings` fixtures are the two answers measured on the Loewe Connect 32 (design.md, Context). Each task: failing test first, then the code, then `python -m pytest -q` green. Every changed file gets its "Modified in 2026 by quasipapa …" line (or has it extended).

## 1. Detect the sound output

- [x] 1.1 Add a `GetSettings` parser to `parsers.py`: amplifier name when `SoundViaCec` points at a non-`#` entry of `SoundViaCecVec`, else `None` (TV speakers). Verify with tests for the AVR answer (`AVR-X4000`), the TV-speaker answer, a missing/empty answer, an out-of-range index and a `#` entry.
- [x] 1.2 In the coordinator poll, read `GetSettings` while the TV is on and put the sound output into `data["device"]` (cleared in standby and when the TV doesn't answer). Debug-log the raw sound fields. Verify with a test that a poll with the AVR answer, and one with the TV-speaker answer, gives the right sound output, and that the standby data has none (diagnostics then carry it through `data`).
- [x] 1.3 Add `sound_output` to the media player's `extra_state_attributes` (amplifier name or `tv`, absent while off). Verify with tests for the three cases.

## 2. Choose the amplifier media player

- [x] 2.1 Add `CONF_AMPLIFIER_ENTITY = "amplifier_entity"` to `const.py` and an optional `EntitySelector` (domain `media_player`, the Loewe TV's own media player excluded) to the Settings step in `config_flow.py`, kept with the other options. Clearing it stores no entity. Add the label and a line of description to `translations/en.json`. Verify with options-flow tests: save an entity, clear it, and keep the TMDB key and cache settings intact.
- [x] 2.2 Apply the option in `coordinator.apply_options` without a reload, and keep the coordinator's routing for the slider only: the usable amplifier entity (amplifier active and entity state not `unavailable`/`unknown`/`off`, else none) and one call that runs `volume_set` on it through `media_player.volume_set`. Remove `toggle_mute`, `async_amplifier_key` and `AMPLIFIER_KEY_ACTIONS`. Verify with tests: no entity with the TV speakers active, or with no option, or with the entity unavailable/off/missing; the entity once all conditions hold; the `volume_set` call captured with `async_mock_service`.

## 3. Media player

- [x] 3.1 Make `supported_features` follow the route: `VOLUME_STEP | VOLUME_MUTE` always; `VOLUME_SET` with the TV speakers or a usable amplifier entity. Verify with tests: TV speakers (all three), amplifier with a usable entity (all three), amplifier without one or with it unavailable/off (step and mute, no set), recording transport features unchanged.
- [x] 3.2 Route the commands while an amplifier is active: volume up/down inject `vol_up`/`vol_down`; mute injects `mute` only when the TV's reported mute state differs from the requested one; after a key, refresh the coordinator at once. Volume set goes to the amplifier entity. With the TV speakers, everything goes to the TV as before. Verify with tests: volume up sends one `InjectRCKey` with key 21 and no `SetVolume`, and calls no amplifier service, with and without an entity chosen; mute with the TV reporting not muted sends key 13 once, and with the TV reporting muted sends nothing; `volume_set` 0.30 calls the amplifier's `volume_set` 0.30 and sends no `SetVolume`; with the TV speakers, `SetVolume`/`SetMute` go to the TV as before.
- [x] 3.3 While the slider goes to the amplifier entity, take `volume_level` from it and follow its state changes (subscribe again when the option changes). `is_volume_muted` is always the TV's `GetMute`. Verify with tests: the amplifier entity's `volume_level` changing to 0.42 shows 0.42 on the Loewe media player without a poll; the amplifier entity reporting muted while the TV reports not muted gives not muted; with no entity chosen, the TV's level is reported.

## 4. Buttons and remote

- [x] 4.1 Volume Up, Volume Down and Mute button entities: revert to plain TV keys (as on `main`), and drop the fork notice from `button.py` if the file ends up unchanged. Verify with tests: with the amplifier active and an available amplifier entity chosen, each button sends its `InjectRCKey` and calls no amplifier service.
- [x] 4.2 `remote.send_command`: revert to plain TV keys (as on `main`), and drop the fork notice from `remote.py` if the file ends up unchanged. Verify with tests: with the amplifier active and an entity chosen, `mute` and `volume_up` with `num_repeats: 3` send the TV keys (one and three `InjectRCKey`) and call no amplifier service.

## 5. Documentation and checks

- [x] 5.1 README: under Media Player features, describe sound output detection, the `sound_output` attribute, and volume through an external amplifier (up/down/mute as TV keys over CEC, mute state from the TV, slider through the amplifier media player). Under the Configure menu, describe the **Amplifier media player** setting, how to set it up (add the amplifier's own integration first, e.g. Denon AVR, then pick its media player) and what happens without it (no slider; up/down/mute still work). Remove the earlier notes that buttons and remote act on the amplifier media player. Verify that the README describes every user-visible point of the proposal.
- [x] 5.2 Run `python -m pytest -q` and `OPENSPEC_TELEMETRY=0 npx -y @fission-ai/openspec@2.3.0 validate --all --strict`; both pass.
- [x] 5.3 Put the manual checks for a real Loewe TV with a CEC amplifier into the pull request:
  - Switch the sound output in the TV menu between TV speakers and amplifier: `sound_output` follows within one poll (spec: "Output switched on the TV").
  - Amplifier active, no amplifier media player chosen: volume up/down and mute on the Loewe media player change the amplifier audibly, and the mute display follows (spec: "Amplifier follows the volume keys"). There is no slider.
  - Amplifier active, amplifier media player chosen: the slider changes the amplifier audibly (spec: "Amplifier follows the slider"). Changing the volume on the amplifier's own remote moves the Loewe media player's level.
  - Volume Up/Down/Mute buttons and `remote.send_command` `vol_up`/`vol_down`/`mute` change the amplifier.
  - TV speakers: slider, mute, buttons and remote change the TV volume as before.
  - Measured on 2026-12-10 (no entity chosen): the TV's reported level does not follow a volume change made on the amplifier over the network (design.md, Context).

## Workflow follow-up

- Archive the change in the same pull request as the implementation (`/openspec-archive-change`), so `openspec/specs/volume-control` lands on `main` together with the code.
- Pull request from `fix/route-volume-to-external-amplifier` into `main`, answering `.github/pull_request_template.md`.
