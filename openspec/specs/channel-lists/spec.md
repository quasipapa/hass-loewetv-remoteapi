# channel-lists Specification

## Purpose
Support TVs with several tuners (for example DVB-T and satellite), each with its own favourites list and full channel list: the current programme is shown whichever list the TV is tuned from, and the media browser keeps the lists apart.

## Requirements

### Requirement: Every channel list is loaded
The integration SHALL load every favourites list (`favlist` views) and every full channel list (`fastscan` views) the TV reports, and SHALL leave out lists without channels. A list is named as the TV names it, or by its view name when it has none.

#### Scenario: TV with a DVB-T and a satellite tuner
- **WHEN** the TV reports a favourites list and a full list for each of two tuners
- **THEN** the integration loads two favourites lists and two full lists

#### Scenario: Empty list
- **WHEN** one of the TV's lists contains no channels
- **THEN** that list does not appear anywhere in the integration

### Requirement: The current channel is recognised in any list
The media player SHALL show the channel and its current programme whichever list the TV is tuned from. A channel is identified independently of the list it was tuned from; when it is in a favourites list, the favourites entry (name and number) is shown.

#### Scenario: Tuned from the second tuner's full list
- **WHEN** the TV plays a channel that is only in the satellite full list
- **THEN** the media player shows that channel's name and current programme

#### Scenario: Channel in favourites and in the full list
- **WHEN** the TV plays a channel that is in both a favourites list and a full list
- **THEN** the media player shows the favourites entry

### Requirement: Media browser folders per list
The media browser folders Favourites and All channels SHALL show the channels directly when there is one list of that kind, and one sub-folder per list, named after the list, when there are several.

#### Scenario: Two favourites lists
- **WHEN** the TV has a DVB-T and a satellite favourites list and the user opens Favourites
- **THEN** the media browser shows two sub-folders named after the two lists, each with its own channels

#### Scenario: One favourites list
- **WHEN** the TV has one favourites list and the user opens Favourites
- **THEN** the media browser shows its channels without a sub-folder

### Requirement: Guide per list
The Guide folder SHALL offer the favourites lists, or every full list when the TV has no favourites, containing only channels that have programme guide data (a DVB triplet). With several such lists it SHALL show one sub-folder per list; lists left without channels are not shown.

#### Scenario: Guide with two favourites lists
- **WHEN** the TV has two favourites lists and the user opens Guide
- **THEN** the media browser shows one sub-folder per favourites list

#### Scenario: No favourites
- **WHEN** the TV has no favourites lists
- **THEN** the Guide offers the full channel lists instead

#### Scenario: Channel without guide data
- **WHEN** a channel in a list has no DVB triplet
- **THEN** it does not appear in the Guide
