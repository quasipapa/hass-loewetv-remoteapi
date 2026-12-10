# volume-control Specification

## Purpose

Volume and mute from Home Assistant reach whatever plays the TV's sound: the TV's own speakers, or an external amplifier connected over HDMI-CEC, which the TV reaches only through its volume keys and Home Assistant reaches through the amplifier's own media player.

## Requirements

### Requirement: The active sound output is detected
While the TV is on, the integration SHALL read which sound output the TV uses at each poll. The output is an amplifier when the TV reports an HDMI-CEC audio system as its sound output, and the TV speakers otherwise, including when the TV does not report it.

#### Scenario: Sound through an amplifier
- **WHEN** the TV reports the HDMI-CEC audio system "AVR-X4000" as its sound output
- **THEN** the integration treats the amplifier "AVR-X4000" as the active sound output

#### Scenario: Sound through the TV speakers
- **WHEN** the TV reports its own speakers as the sound output
- **THEN** the integration treats the TV speakers as the active sound output

#### Scenario: TV does not report the sound output
- **WHEN** the TV's answer has no sound output, or cannot be read
- **THEN** the integration treats the TV speakers as the active sound output

#### Scenario: Output switched on the TV (manual)
- **WHEN** the user switches the sound output in the TV's menu between the TV speakers and the amplifier
- **THEN** the media player's `sound_output` attribute follows within one poll

### Requirement: The media player shows the sound output
The Loewe media player SHALL have a state attribute `sound_output`: the amplifier's name as the TV reports it while an amplifier is active, and `tv` while the TV speakers are active. When the TV is off, the attribute SHALL be absent.

#### Scenario: Amplifier active
- **WHEN** the TV is on and plays through the amplifier "AVR-X4000"
- **THEN** the media player's `sound_output` attribute is `AVR-X4000`

#### Scenario: TV speakers active
- **WHEN** the TV is on and plays through its own speakers
- **THEN** the media player's `sound_output` attribute is `tv`

### Requirement: An amplifier media player can be chosen
Configure → Settings SHALL offer an optional field "Amplifier media player" that accepts one `media_player` entity, used for the volume slider and the volume level while an amplifier is active. A change of this setting SHALL take effect without reloading the integration. Clearing the field removes the link.

#### Scenario: Amplifier media player chosen
- **WHEN** the user picks `media_player.denon_avr_x4000` as the amplifier media player and saves
- **THEN** the integration uses it for the volume slider while the TV plays through an amplifier, without a reload

### Requirement: Volume steps and mute reach the amplifier through the TV
While an amplifier is the active sound output, the Loewe media player SHALL send volume up and volume down as the TV's `vol_up` and `vol_down` keys, and mute as the TV's `mute` key, whether or not an amplifier media player is chosen. It SHALL send the mute key only when the mute state the TV reports differs from the requested one.

#### Scenario: Volume up with the amplifier active
- **WHEN** the amplifier is active and the user presses volume up on the Loewe media player
- **THEN** the TV receives the `vol_up` key and no volume command, and no amplifier media player is called

#### Scenario: Mute with the amplifier active
- **WHEN** the amplifier is active, the TV reports not muted, and the user mutes the Loewe media player
- **THEN** the TV receives the `mute` key once

#### Scenario: Mute requested in the state the TV already reports
- **WHEN** the amplifier is active, the TV reports muted, and the user mutes the Loewe media player
- **THEN** the TV receives no key

#### Scenario: Amplifier follows the volume keys (manual)
- **WHEN** the Loewe TV plays through a CEC amplifier and the user presses volume up, volume down and mute on the Loewe media player
- **THEN** the amplifier's volume changes by one step each and it mutes audibly

### Requirement: The mute state comes from the TV
While an amplifier is active, the Loewe media player SHALL report the mute state the TV reports, which follows the amplifier over CEC, and not the amplifier media player's mute state.

#### Scenario: Amplifier media player reports a different mute state
- **WHEN** the amplifier is active, the chosen amplifier media player reports muted, and the TV reports not muted
- **THEN** the Loewe media player reports not muted

### Requirement: The volume slider goes to the amplifier media player
While an amplifier is the active sound output and the chosen amplifier media player is available (its state is not `unavailable`, `unknown` or `off`), the Loewe media player SHALL send volume set to it through Home Assistant's `media_player.volume_set` action and not to the TV, and SHALL report its volume level, updated when its state changes.

#### Scenario: Volume slider with the amplifier active
- **WHEN** the amplifier is active, an available amplifier media player is chosen, and the user sets the Loewe media player's volume to 0.30
- **THEN** Home Assistant sets the amplifier media player's volume to 0.30 and the TV receives no volume command

#### Scenario: Amplifier volume changed elsewhere
- **WHEN** the volume slider goes to the amplifier media player and its volume level changes to 0.42 (e.g. from its own remote)
- **THEN** the Loewe media player's volume level becomes 0.42 without waiting for the next poll

#### Scenario: Amplifier follows the slider (manual)
- **WHEN** the Loewe TV plays through a CEC amplifier that is linked as amplifier media player and the user moves the Loewe media player's volume slider
- **THEN** the amplifier's volume changes audibly

### Requirement: Volume controls follow where volume can go
The Loewe media player SHALL offer volume step and mute whenever the TV is on. It SHALL offer volume set while the TV speakers are active, or while an amplifier is active and an available amplifier media player is chosen. Otherwise it SHALL offer no volume set and SHALL keep reporting the volume level the TV reports.

#### Scenario: Amplifier active without a chosen media player
- **WHEN** the amplifier is active and no amplifier media player is chosen
- **THEN** the Loewe media player offers volume step and mute but no volume set, and reports the volume level the TV reports

#### Scenario: Chosen amplifier media player unavailable
- **WHEN** the amplifier is active and the chosen amplifier media player is `unavailable` or `off`
- **THEN** the Loewe media player offers volume step and mute but no volume set

#### Scenario: TV speakers active
- **WHEN** the TV speakers are active
- **THEN** the Loewe media player offers volume set, volume step and mute, and sends them to the TV as before (`SetVolume`, `SetMute`), whether or not an amplifier media player is chosen

### Requirement: Volume buttons and remote volume keys stay TV keys
The Volume Up, Volume Down and Mute button entities and `remote.send_command` with `vol_up`, `vol_down`, `mute` or their aliases SHALL send the TV key, whatever the sound output and whether or not an amplifier media player is chosen. With an amplifier active, the TV passes the key on to it over CEC.

#### Scenario: Volume Up button with an amplifier media player chosen
- **WHEN** the amplifier is active, an available amplifier media player is chosen, and the user presses the Volume Up button entity
- **THEN** the TV receives the `vol_up` key and no amplifier media player is called

#### Scenario: Remote mute command with the amplifier active
- **WHEN** the amplifier is active and an automation sends `mute` with `remote.send_command`
- **THEN** the TV receives the `mute` key
