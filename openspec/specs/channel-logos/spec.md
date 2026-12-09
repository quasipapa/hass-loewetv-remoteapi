# channel-logos Specification

## Purpose
Show channel logos in the media browser (channel lists, favourites, Guide) and as the media player picture when there is no programme picture, from the tv-logo/tv-logos collection, without an account.

## Requirements

### Requirement: Logo folders by country
The integration SHALL take logos from the tv-logos folder of the country set in Home Assistant, and from the international folder. A folder listing that cannot be read SHALL be tried again after 30 minutes at the earliest, because GitHub allows 60 unauthenticated requests an hour.

#### Scenario: Home in Germany
- **WHEN** Home Assistant's country is DE
- **THEN** logos come from the germany folder, and from the international folder for channels not found there

#### Scenario: GitHub unreachable
- **WHEN** the folder listing cannot be read
- **THEN** channels show no logo, and the listing is tried again 30 minutes later at the earliest

### Requirement: Channel names are matched to logos
A channel name SHALL be matched to a logo file name after removing resolution markers (such as "HD", also when glued to the name), bracketed parts and the file's country suffix, and after folding (case, umlauts, accents, punctuation). If the whole name has no logo, shorter forms from the first words down to the first word SHALL be tried, so regional variants show the main channel's logo. A small alias table covers names that differ from the logo file (for example "hr-fernsehen" → "hr").

#### Scenario: Resolution suffix
- **WHEN** the channel is called "ZDF HD"
- **THEN** it shows the ZDF logo

#### Scenario: Regional variant
- **WHEN** the channel is called "BR Fernsehen Süd HD" and there is no logo for the regional variant
- **THEN** it shows the BR Fernsehen logo

#### Scenario: Whole name wins over a shorter one
- **WHEN** the whole channel name has a logo in any folder
- **THEN** that logo is used, not the logo for a shorter form of the name

### Requirement: Logos fit the media browser tiles
In the media browser a logo SHALL be shown scaled into a transparent 2:3 tile of 400 × 600 pixels, at most 80 % of the tile's width and height and centred, so that the browser shows the whole logo instead of cropping it. The media player picture SHALL be the logo as published.

#### Scenario: Wide logo
- **WHEN** a logo is much wider than tall
- **THEN** the media browser tile shows the whole logo, centred, without cropping

#### Scenario: Logos in the media browser (manual)
- **WHEN** the user opens Favourites in Home Assistant's media browser
- **THEN** every channel with a logo shows it completely

### Requirement: AV inputs show no logo
Inputs such as HDMI SHALL NOT get a channel logo.

#### Scenario: Inputs folder
- **WHEN** the user opens the inputs in the media browser
- **THEN** the inputs are listed without logos
