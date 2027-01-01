<!-- Copyright (c) 2026 Almoon-D. All rights reserved. -->

# Ideas kept for later

Good ideas that are not built: the owner's own, and those of the outside review by ChatGPT
Astra (PR 51). The owner's ruling (decision 0058): lack of a test is a reason to wait, not to discard. This list
schedules nothing: the owner picks an idea and its session gets a prompt from
`docs/sessions/TEMPLATE.md`. Remove an idea here when it lands. Smaller faults are in
`ROADMAP.md` → Follow-ups.

"Source" is the owner, or the prompt under `docs/sessions/` on the branch `planning/astra-6-3-session-0`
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

## For the farmer, once the product is finished

| Idea | What it gives | When | Source |
|---|---|---|---|
| The farmer's own soil samples: several points marked on the land, each with its date and what the laboratory found (texture, pH, organic matter, nitrogen, phosphorus, potassium, salts), and an estimate for the rest of the land | The top soil beside what lies below it, with the farmer's figures and not only SoilGrids' 250 m | After the water product is finished (the owner's words: complementary to it) | owner, 2027-01-01 |

To settle before building it:

- Two kinds of figure. Texture, organic matter and pH change slowly, and may be estimated between
  points. Nitrogen as nitrate moves with rain, watering and fertiliser: a value with its date at its
  point, not a map that lasts. Expected, not measured here: check it first in published field trials.
- How many samples a land needs before an estimate between them beats their plain mean. Test it by
  leaving samples out, as with the water; below that number, show the points alone.
- What is known already can guide it: SoilGrids, the slope and the kinds of ground of the zones may
  say where to take each sample, which is useful from the first one.
- "Oxygen in the soil" is rarely a laboratory figure: compaction and standing water stand for it.
- The samples are the owner's private data: in `data/`, like the wells (hard rule 6).

## For trust in the map

| Idea | What it gives | When | Source |
|---|---|---|---|
| Does the index beat a simple rule (permeability, nearest well)? Leave out each well and its neighbours | The honest value of the map, by area | Once there are wells recorded independently of the inventory | m02 |
| Count the terrain once: slope, wetness and drainage come from the same heights and each has its own weight | An index that does not lean on one input three times | With wells recorded independently, to weigh the change; the zones inside a farm do not use the index | m02 |
| The date and edition of each layer, and "refresh" that keeps the old map beside the new | Whether a change is the ground's or the data's | When a source publishes a new edition | m01 |
| Depth from levels of the same aquifer and date only; kriging tried against today's method | Narrower ranges where the data allow it | With more levels: at least 30 independent sites in one aquifer | h01, h02 |
| In the section, more than one possible shape of the layers (the second most probable material and the written list are there, decision 0061) | Shows doubt as doubt | With the first borehole log of the owner's | g01 |

## For the wells and other people

| Idea | What it gives | When | Source |
|---|---|---|---|
| A well's history: every correction kept, screens, pumping test, still and pumping level, dry or too little | The owner's record is worth more than the map | With the owner's first complete well record | w01 |
| Export and import of that history without loss | A change of computer loses nothing | With the previous one | w01 |
| The app shows the photo of each spot that may be a well near the farm, and the owner says yes or no | Neighbours to ask, where no register is public; each yes is a known well | When the program that proposes them fits the mini PC (4 minutes per 9 km² on 4 cores), or is run elsewhere | decision 0074 |
| Sharing wells between installations, with consent and withdrawal | More data for everybody | Only if other people use Subphora | w02, w03, w04 |

## For using it on a phone

| Idea | What it gives | When | Source |
|---|---|---|---|
| Watch someone use it for the first time, without help | The faults its authors no longer see | At each change of the screen; the owner's try on 2026-12-24 found the largest one (decision 0057) | REVIEW |
| Time and disk used on the mini PC | Whether a farm's map is quick enough at home | When it is deployed | REVIEW |
