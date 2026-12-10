# Design

## Context

See proposal.md (Why) for the problem. The requirements are in `specs/volume-control/spec.md`.

Today volume works like this: each poll (10 s) reads `GetVolume` (0–999999, shown as 0–1) and `GetMute`. Volume set and mute call `SetVolume`/`SetMute`. Volume up/down use Home Assistant's default (volume set ± `volume_step` 0.01). The Volume Up/Down/Mute buttons and `remote.send_command` inject l2700 keys 21/20/13.

The following was measured on a Loewe Connect 32 (SL320F, SW 5.4.6.0) connected to a Denon AVR-X4000 over HDMI ARC/CEC. The Denon's real state was read from its own web interface.

| | TV speakers | AVR over HDMI |
| --- | --- | --- |
| `GetSettings` → `SoundViaCec` | `0` | `1` |
| `GetSettings` → `SoundViaCecVec` | `#3002`, `AVR-X4000` | `#3002`, `AVR-X4000` |
| `GetSettings` → `SoundComponentPlaybackVia` | `6` | `6` |
| `GetSettings` → `SoundVia` / `SoundViaVec` | `0` / empty | `0` / empty |

With the AVR active (2026-12-10):

| Path | Reaches the AVR | What is reported afterwards |
| --- | --- | --- |
| Injected l2700 keys `vol_up` / `vol_down` | yes, one step (0.5 dB) each | `GetVolume` is read from the AVR again |
| Injected l2700 key `mute` | yes, mutes and unmutes audibly | `GetMute` follows (1, then 0) |
| `SetVolume` / `SetMute` | no | only the TV's own value changes |
| Denon integration `volume_set` | yes | the Denon entity follows |
| Denon integration `volume_mute` | no, ignored in both directions | the Denon reported `Mute=on` while it played audibly, until a CEC mute key toggled it |
| Change on the Denon over the network | – | `GetVolume` stays at the old value |

On 2026-12-09 a first test reported that the keys did not reach the AVR. It was misread: one key changes the volume by only 0.5 dB. Raw RC5 key events (`RCRawKeyEvent`) are accepted by the TV and ignored. `#3002` is one of the TV's text references, like the `#3051` that names the AV channel list.

## Goals / Non-Goals

**Goals:**
- Volume up/down and mute work with an amplifier without any set-up, through the TV.
- The volume slider works with an amplifier as soon as its media player is chosen.
- Without an amplifier, the TV sees exactly the same requests and keys as today, plus one read-only `GetSettings` per poll.

**Non-Goals:**
- Changing how volume works with the TV speakers.
- Supporting several amplifiers per TV, or a different amplifier per input.

## Decisions

### Detect the amplifier from `GetSettings`
`SoundViaCec` is an index into `SoundViaCecVec`. The output is an amplifier when the index points at an entry that is a name, not a TV text reference (an entry that starts with `#`). That entry is the amplifier's name. A missing or unreadable answer, an index outside the list, or a `#` entry all count as the TV speakers. Testing for the `#` entry, and not for index 0, still works if another TV lists its entries in a different order.

`GetSettings` is read in every poll while the TV is on, so a switch made in the TV's menu shows up within 10 s. In standby the sound output is cleared.

Rejected alternatives:
- `SoundComponentPlaybackVia` / `SoundVia`: both had the same value in both states.
- A manual "external amplifier" switch in the options: the TV already reports the output, and the user switches it on the TV. A manual switch would go stale.
- Reading `GetSettings` less often to save a request: it is read-only and cheap, and a slow switch-over would look like the original bug.

### Volume steps and mute: the TV's keys, passed on over CEC
While an amplifier is active, volume up/down inject `vol_up`/`vol_down`, and mute injects `mute`, whether or not an amplifier media player is chosen. The mute key toggles, so it is only sent when the requested state differs from the TV's last reported `GetMute`. After each key, the coordinator refreshes at once, so that the reported level and mute state follow without waiting for the next poll.

The mute state shown is the TV's `GetMute`, which follows the amplifier over CEC. The Denon's own mute state is not used: it was wrong while the TV controlled mute over CEC.

Rejected alternatives:
- Sending volume up/down and mute to the amplifier media player (the first version of this change): the Denon ignores network mute while it plays TV audio over ARC, and its reported mute state was wrong, so the mute button kept sending "unmute" without effect.
- `SetVolume`/`SetMute`: they do not reach the amplifier.

### The volume slider: the amplifier's own media player
The TV has no command that sets the amplifier's absolute level. The slider (`volume_set`) therefore goes to the chosen amplifier media player through `media_player.volume_set` (`blocking=True`, so errors reach the caller). The media player is used while an amplifier is active and its state exists and is not `unavailable`, `unknown` or `off`. While it is used, `volume_level` is read from its state, and the Loewe media player follows its state changes (`async_track_state_change_event`, followed again when the option changes). This is needed because the TV's `GetVolume` does not follow changes made over the network.

Without such an entity, the Loewe media player offers no slider while an amplifier is active. It still shows the TV's `GetVolume`, which the TV refreshes after each key.

Rejected alternatives:
- Emulating the slider with repeated keys: 0.5 dB per key over CEC is slow and imprecise for large jumps.
- Dropping the option and offering keys only: the user wants the slider.
- Matching the amplifier entity automatically by the CEC name: the match is fuzzy, and a wrong guess is worse than none.

### The coordinator owns the routing
The coordinator keeps the active sound output (from the poll) and the chosen amplifier entity (from the options, applied in `apply_options` without a reload). It answers "which entity does the slider go to now, if any?" and offers one call that runs `volume_set` on it. The media player chooses between key, `SetVolume`/`SetMute` and the amplifier entity from the sound output and that answer.

### Buttons and remote stay plain TV keys
The Volume Up/Down/Mute buttons and `remote.send_command` keep injecting the TV key in every case. With an amplifier active, the TV passes the key on over CEC, which is exactly what these entities are for. The first version routed them to the amplifier media player. That is reverted, because it brought back the broken network mute.

### Media player features
`VOLUME_STEP` and `VOLUME_MUTE` are always offered. `VOLUME_SET` is offered with the TV speakers, or with an amplifier and a usable amplifier entity. With the TV speakers, volume up/down still use Home Assistant's default (set ± 0.01), so the TV gets the same requests as before. Cards that show +/- buttons only for `VOLUME_STEP` now show them.

### Option
The options key is `amplifier_entity`. The field is an `EntitySelector` for domain `media_player` that excludes the Loewe TV's own media player. Clearing the field stores no entity.

### State attribute
`sound_output` is in `extra_state_attributes`: the amplifier name, or `tv`. It is left out while the TV is off. The value is also in diagnostics (part of the poll data). The raw sound settings are logged at debug level, to help with TVs that report them differently.

## Risks / Trade-offs

- [Only one TV model and firmware was measured] → Anything unexpected counts as the TV speakers, which is today's behaviour. The raw sound settings are logged at debug level, and the detected output is in diagnostics.
- [The mute key toggles: if the TV's reported mute state is stale, one press can do the opposite] → The coordinator refreshes right after each key. The TV's `GetMute` followed the key at once in the test.
- [Another amplifier might not pass CEC volume keys on] → The keys are what the TV's own remote sends. An amplifier that ignores them would not work with the TV's remote either.
- [The TV's level is stale after a network change on the amplifier, when no amplifier entity is chosen] → It is only shown, not used for control, and the TV refreshes it after the next key.
- [The amplifier's integration may report `volume_level` on a different scale from the TV's] → While an entity is chosen, level and slider both use the entity's own scale.

## Migration Plan

No data migration: the new option is absent at first. Without an amplifier, nothing changes for users. Users with an amplifier get working volume keys and mute at once, and the slider after choosing the amplifier media player. Rollback means installing the previous release.
