# Proposal

## Why

When a Loewe TV plays its sound through an external amplifier over HDMI ARC/CEC, the Loewe media player's volume slider and mute do nothing audible. They use the TV's `SetVolume` and `SetMute`, which only change a value inside the TV. The amplifier stays as it is. Tested on a Loewe Connect 32 (SW 5.4.6.0) with a Denon AVR-X4000, the TV's `vol_up`, `vol_down` and `mute` keys do reach the amplifier: the TV passes them on over CEC, and the TV's reported mute state follows. The amplifier's own Home Assistant integration can set the volume over the network. The Denon ignores mute over the network, though, and can report a wrong mute state. Today the integration shows a slider and a mute button that look as if they work but have no effect.

## What Changes

- The integration reads which sound output the TV uses (the TV's settings report it: TV speakers, or an HDMI-CEC audio system by name) and keeps it up to date while the TV is on.
- The Loewe media player gets a new state attribute `sound_output`: the name of the CEC audio system while one is active (e.g. `AVR-X4000`), else `tv`.
- While the TV plays through an amplifier:
  - the Loewe media player's volume up, volume down and mute are sent as the TV's `vol_up`, `vol_down` and `mute` keys, which reach the amplifier over CEC. Mute sends the key only when the TV's reported mute state differs from the requested one;
  - the Loewe media player's mute state is the one the TV reports;
  - volume up/down and mute stay available whether or not an amplifier media player is chosen.
- **Configure → Settings** gets a new optional field, **Amplifier media player**: an entity picker for the amplifier's own media player in Home Assistant (e.g. from the Denon AVR integration). While the TV plays through an amplifier and this media player is available, the Loewe media player's volume slider (volume set) goes to it, and the volume level shown comes from it.
- While the TV plays through an amplifier and no amplifier media player is chosen (or it is unavailable), the Loewe media player offers no volume slider; the volume level the TV reports stays visible.
- The Volume Up, Volume Down and Mute button entities and `remote.send_command` keep sending the TV keys, which now reach the amplifier as well.
- With the TV speakers active, everything behaves as before.

Out of scope:

- Finding the amplifier media player automatically by matching the CEC name to entity names.
- Sound outputs other than an HDMI-CEC audio system (the TV's other "sound via" outputs). They are not detected and keep today's behaviour.
- An absolute volume level through the TV alone (the TV has no command that sets the amplifier's level).
- Other remote keys and the media player's other controls.

## Capabilities

### New Capabilities
- `volume-control`: where volume and mute commands from Home Assistant go (TV, TV keys over CEC, or the amplifier's media player), how the active sound output is detected and shown, and which volume controls the media player offers.

### Modified Capabilities

(none)

## Impact

- Code: `coordinator.py` (read the sound output, the amplifier route for the slider), `parsers.py` (parse `GetSettings`), `media_player.py` (features, level, mute, attribute, keys and forwarding), `config_flow.py` and `translations/en.json` (new option), `const.py` (option key). `button.py` and `remote.py` keep their behaviour.
- TV traffic: one more read-only SOAP request (`GetSettings`) per poll while the TV is on. While the amplifier is active, volume up/down and mute become key presses (`InjectRCKey`) instead of `SetVolume`/`SetMute`.
- Home Assistant: the slider calls `media_player.volume_set` on the chosen amplifier entity. No new dependencies.
- Docs: README (media player features, options, amplifier set-up).
