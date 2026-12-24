<!-- Copyright (c) 2026 Almoon-D. All rights reserved. -->

# Ideas kept for later

Good ideas from the outside review by ChatGPT Astra (PR 51) that are not built. The owner's
ruling (decision 0058): lack of a test is a reason to wait, not to discard. This list
schedules nothing: the owner picks an idea and its session gets a prompt from
`docs/sessions/TEMPLATE.md`. Remove an idea here when it lands. Smaller faults are in
`ROADMAP.md` → Follow-ups.

"Source" is the prompt under `docs/sessions/` on the branch `planning/astra-6-3-session-0`
(kept for this; its `docs/session-zero/` holds the evidence). Its entry gates, approvals and
"draft only" rules do not apply here.

## First, because they change what the owner decides

| Idea | What it gives | When | Source |
|---|---|---|---|
| Ask first how much water, for what, in which months and at what peak flow | Legal limits, cost and candidates answer that need; today the volume is one configured value (7,000 m³ a year) | Now possible | d01 |
| Compare drilling with the alternatives: an existing well, another area, a limited trial, doing nothing | The screen can say "do not drill yet" and why | After the water need | d01 |
| Editable cost scenarios: the owner's quotes, a dry hole, power, water analysis, yearly costs | A budget that is the owner's, with the bad case in it | When the owner has a quote | d01 |

## For the farms

| Idea | What it gives | When | Source |
|---|---|---|---|
| Open one parcel of a farm by itself, and open the farm when one parcel is not found | No dead end with a partial farm; the missing parcel is named | Now possible | f01 |
| For each parcel: its candidates, its legal answer, and whether it was assessed | A farm across two basins or towns is not read as one answer | With the previous one | f01 |
| The same land gives the same index alone or inside a farm, tested | Trust in comparing parcels | With the zones | f01 |

## For trust in the map

| Idea | What it gives | When | Source |
|---|---|---|---|
| Does the index beat a simple rule (permeability, nearest well)? Leave out each well and its neighbours | The honest value of the map, by area | Once there are wells recorded independently of the inventory | m02 |
| Count the terrain once: slope, wetness and drainage come from the same heights and each has its own weight | An index that does not lean on one input three times | With wells recorded independently, to weigh the change; the zones inside a farm do not use the index | m02 |
| The date and edition of each layer, and "refresh" that keeps the old map beside the new | Whether a change is the ground's or the data's | When a source publishes a new edition | m01 |
| Depth from levels of the same aquifer and date only; kriging tried against today's method | Narrower ranges where the data allow it | With more levels: at least 30 independent sites in one aquifer | h01, h02 |
| The trend scenario tested against the past | Whether "if the trend continues" ever held | Now possible, on the piezometers already loaded | h01 |
| In the section, more than one possible shape of the layers (the second most probable material and the written list are there, decision 0061) | Shows doubt as doubt | With the first borehole log of the owner's | g01 |

## For the wells and other people

| Idea | What it gives | When | Source |
|---|---|---|---|
| A well's history: every correction kept, screens, pumping test, still and pumping level, dry or too little | The owner's record is worth more than the map | With the owner's first complete well record | w01 |
| Export and import of that history without loss | A change of computer loses nothing | With the previous one | w01 |
| Sharing wells between installations, with consent and withdrawal | More data for everybody | Only if other people use Subphora | w02, w03, w04 |

## For using it on a phone

| Idea | What it gives | When | Source |
|---|---|---|---|
| Watch someone use it for the first time, without help | The faults its authors no longer see | At each change of the screen; the owner's try on 2026-12-24 found the largest one (decision 0057) | REVIEW |
| Plainer words, and server commands out of the main text | Less to read before acting | Now possible | REVIEW |
| Markers that do not cover each other | Every candidate can be tapped | Now possible | REVIEW |
| Time and disk used on the mini PC | Whether a farm's map is quick enough at home | When it is deployed | REVIEW |
