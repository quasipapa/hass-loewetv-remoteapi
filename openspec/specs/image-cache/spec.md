# image-cache Specification

## Purpose
Keep channel logos and programme pictures on Home Assistant's disk, so each is fetched online only once and is available after a restart; let the user clear each part or turn the cache off.

## Requirements

### Requirement: Cache location and contents
The integration SHALL keep its cache in Home Assistant's cache folder, `/config/.cache/loewe`, which Home Assistant leaves out of backups: logo folder listings, logos and logo tiles under `logos`, and title lookups and programme pictures under `artwork`. Programme pictures SHALL be stored per picture, so the episodes of one series share one file.

#### Scenario: After a restart
- **WHEN** Home Assistant restarts and the user opens a list that was shown before
- **THEN** its logos and programme pictures come from the cache without network requests

#### Scenario: Episodes of one series
- **WHEN** two episode titles of one series lead to the same picture
- **THEN** the picture is stored once

### Requirement: Online only when missing
The integration SHALL fetch a logo, a logo listing or a programme picture online only when it is not in the cache. A logo folder listing SHALL be read again after 30 days, to pick up new logos; when that fails, the old listing SHALL be used. A title without a picture SHALL be looked up again after 7 days.

#### Scenario: Title without a picture
- **WHEN** a title had no picture and is shown again within 7 days
- **THEN** no source is asked

#### Scenario: Old logo listing
- **WHEN** the cached listing is older than 30 days and GitHub cannot be reached
- **THEN** the old listing is used

### Requirement: Unused entries are removed
Entries not used for 90 days SHALL be removed, together with their files, when the cache is first used after a start.

#### Scenario: Picture unused for 90 days
- **WHEN** Home Assistant starts and a cached picture has not been used for 90 days
- **THEN** the picture and its file are removed

### Requirement: Options menu
The integration's options SHALL be a menu with three entries: Settings (TMDB API key and "Turn the image cache off"), "Delete channel logos" and "Delete programme pictures". Deleting SHALL empty that part of the cache and confirm it; logos and pictures are fetched again when next shown, and the programme on air is looked up again at the next poll.

#### Scenario: Delete channel logos
- **WHEN** the user chooses "Delete channel logos"
- **THEN** the logo cache is emptied, a confirmation is shown, and logos are fetched again when next shown

#### Scenario: Options menu in Home Assistant (manual)
- **WHEN** the user opens Settings → Devices & services → Loewe TV → Configure
- **THEN** the menu shows Settings, Delete channel logos and Delete programme pictures

### Requirement: Cache can be turned off
With "Turn the image cache off" set, the integration SHALL neither read nor write the disk cache and SHALL fetch logos and pictures online. Files already in the cache SHALL stay, for when the cache is turned on again.

#### Scenario: Cache turned off
- **WHEN** the cache is off and a logo is shown
- **THEN** the logo is fetched online and nothing is written to `/config/.cache/loewe`
