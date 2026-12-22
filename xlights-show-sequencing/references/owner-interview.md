# The owner interview: learn their display and their taste by talking

Every display and every owner is different. Before the first song, and whenever the owner wants to
tell you about their show, hold a conversation that turns what they say into rules you can follow
without asking again. The result lives in two places:

- `SHOW_PLAYBOOK.md`: their words, for people and for you to re-read.
- `preferences.json` (from `scripts/preferences.py`): the same answers in a form the tools check on
  every build, prop by prop.

## When to interview

- **First session: the short start only** (SKILL.md Step 0a+: at most five questions, then a first
  passage to watch). Most owners would rather react to a render than answer a long interview, and
  their one-line tweaks afterwards become saved rules. Offer the full tour below as an option: "If
  you'd like, I can also walk your display with you prop by prop, about 20 minutes. Or we can just
  go from your reactions."
- **The owner asks** ("let me tell you about my layout", "I want to explain what I like").
- **Something changes**: new props, a new season, a prop taken down, a new face.
- **Short check-ins** after a review: each correction is a preference. Log it in the correction log
  and in `preferences.json` in the same turn.

## How to hold it

- It is a conversation, not a form. **One question per message**, then wait for the answer before
  the next. A numbered list of questions reads as a form; the first tester asked for them one at a
  time. A follow-up on their answer counts as the next question.
- Use their own prop and group names from their layout, left to right, so they never have to look
  anything up. Start from `python3 scripts/xlights_layout.py "<show folder>"`.
- Offer choices and examples rather than open questions ("On the windows, do you like a chase that
  runs around the frame, bars that sweep across, or a slow colour change?").
- When words are hard, **show, don't ask**: build a taste test (below) and let them pick by number.
- Accept "don't care" and "you decide". Note it and move on.
- Quote them. Their exact words go in `words`; your one-line summary goes beside it. Never put your
  own conclusion in their mouth.
- It can stop and resume. `python3 scripts/preferences.py walk preferences.json` shows what is still open.
- End each round by reading back a short summary and asking "Did I get that right?" Fix what they
  correct before you save.

## What to cover, in order

1. **What they want from you.** How involved they want to be, what to show them and when, and what
   "done" looks like to them.
2. **A tour of the display, from the street.** Ask them to describe it the way a neighbour sees it,
   left to right. Photos or a video of the display help. Settle:
   - the sections they talk about ("left", "the garage", "the yard") and which groups make each one,
     including which edge props belong to which section;
   - props that count as the same kind (a door that should be treated as a window);
   - the hero props (the ones people come to see) and the supporting ones;
   - props in the layout that are not up this year (record them in `not_installed`: never sequence them);
   - groups they talk about that do not exist yet (offer to add them in xLights; never edit the layout
     file from a script).
3. **Overall taste.** What makes a show good to them, a moment from a show they love, how much
   flashing or strobe is too much, how dark is too dark, moving versus solid looks, how much the looks
   should change, what the biggest moment and the ending should look like, and anything they never
   want to see.
4. **Colours.** Their palette, colours they never want (and blends that make them, such as white
   over red giving pink), and colours tied to a prop or a character.
5. **Prop by prop, groups first.** For each kind of prop (windows, roofline, trees, arches, mega tree,
   matrix ...): effects they like on it, effects that look wrong on it, direction and speed, and its
   job in a show (lead, bed, accent on hits). Ask about a single prop only when they say it differs
   from its group.
6. **Their own sequences.** Which ones they are proud of, which parts to copy, which parts they would
   change now. Then study them (SKILL.md Step 0b) and add what you see to `like`, saying where it
   came from ("seen in your 2025 opener").
7. **Singing faces**, if any. Who each character is, how they act between lines, mouth or eye
   preferences, and how the cast is chosen per song. Each face's own colours (mouth, eyes, outline),
   which version of the face they sing with (a prop can have several: Santa, Santa Warm, a bulb in
   Blue or plain) and its outline state: read them from their sequences first (`xsq_tool.py
   face-colours`), and ask only for faces it could not find. A face given the song's colours, or the
   wrong version, looks wrong on the house.
8. **Songs and the show.** What kind of music, how long a show runs, how songs start and end.
   Don't ask about every kind of sound up front. When a song brings a distinct sound (bass wubs,
   quiet plucks, bells, a riff), ask then, one question, how their display should answer it, and
   record the answer so the next song with that sound needs no question.
9. **Release and limits.** How sequences reach the display (FPP or another player), what you may
   touch, and what needs their OK every time.

## Rate samples: let them choose by watching

```
python3 scripts/sampler.py make  "<show folder>" --target "<a prop>" --target "<a group>" \
        [--effects "Spirals,Galaxy"] [--variants 3] [--colors "#FF0000,#FFFFFF"] --name round1 [--video]
python3 scripts/sampler.py serve "<show folder>" --name round1      # prints the page address
python3 scripts/sampler.py apply "<show folder>" preferences.json --name round1
```

`make` builds each effect on each target in up to three versions (xLights' own new-effect settings,
then the recipes from `effect-settings.json` that fit the prop), renders them with xLights'
no-window render (the xLights the owner has open is not touched) and caches the render. Everything
lives in the show folder's hidden `.ai-draft/samples/<name>/` (on a Mac, xLights can only read
folders the owner has opened in it). With `--video`, and only when xLights is closed, it starts
xLights in the background, exports xLights' own house-preview video of the samples, and closes it.
The page always shows a close-up of each prop's pixels drawn from the render (custom models in
their real shape); with the video it plays the house preview beside it. The house video is small,
so it shows where the look sits on the house, and the close-up shows the detail. Ask the owner to
save and close xLights before a `--video` round; never close it for them.

`serve` prints a page address on this computer only. Give it to the owner: they press Play on each
look, click any words that fit and add their own. Each click is saved at once. Then `apply` writes
them into `preferences.json` (after a backup): `like` / `avoid` / `never` per prop, `never_effects`
for "never anywhere", and every rating with its exact settings under `props.<name>.ratings`. Read
the summary it prints; don't re-read the page. Keep rounds small (one or two props, a few effects)
so they finish it.

### Older: a taste sequence to open in xLights

```
python3 scripts/preferences.py taste "<show folder>" --target "<a group>" --target "<a prop>" \
        --colors "#FF0000,#00FF00" --out taste/ --build
```

This writes a short sequence (no music) that plays each candidate effect on each target for a few
seconds, one after another, with a timing track naming each look ("3. <group>: Bars"). The candidates
come from the prop's role, or pass your own with `--effects "Single Strand,Marquee,Bars:direction=right"`.
Ask them to open it in xLights, play it, and say which numbers they like, which they would avoid and
which they never want. Record the answer in their words.

## Recording the answers

`python3 scripts/preferences.py sheet "<show folder>" --out preferences.json` writes the starter
file: every group and prop, left to right, with a role hint and empty lists. Fill it in as you talk:

| Field | What goes in it |
|---|---|
| `palette`, `never_colors` | `#RRGGBB` colours |
| `global.<topic>.words`, `.summary` | their words on taste, energy, motion, variety, big moments, never, faces, release |
| `sections` | `{"left": ["<group>", "<edge prop>"], ...}` named the way they say them |
| `counts_as` | props they treat as another kind, e.g. `{"window_or_door": ["<garage door>"]}` |
| `not_installed` | props in the layout that are not up: plans leave them out of groups and flag them |
| `props.<name>.like / avoid / never` | xLights effect names (`Single Strand`, `Bars` ...) |
| `props.<name>.ratings` | written by `sampler.py apply`: effect, variant, exact settings, the buttons they clicked, their words |
| `never_effects` | effects they never want anywhere (from the sampler's "never anywhere") |
| `props.<name>.words`, `.notes` | their words; direction, speed, role in the show |
| `faces.<name>` | character, voice, look at rest, their own colours (`colours`: mouth, eyes, outline, outline 2), the face version they sing with (`face_definition`), its outline state (`outline_state`), their words |

Write the same answers, in their words, into the playbook (sections 1 to 4 and "Effect preferences by
prop"). When props are added to the layout later, run `sheet ... --merge`: new props are added and
nothing they said is touched.

## Using it on every build

- Put `"preferences": "preferences.json"` in every plan. `xsq_tool.py check` and `build` then use the
  palette as allowed colours, leave not-installed props out of groups, and report:
  - `OWNER ...` when a plan puts a `never` effect on a prop (on the prop itself, a group it sits in,
    or a prop inside a group you targeted), uses a `never` colour, or targets a prop not installed.
    Treat these as errors: change the plan.
  - "owner prefers to avoid ..." for `avoid`: use it only with a musical reason you can name.
- Before planning a passage, run `preferences.py show preferences.json --target "<lead group>"` for
  each lead prop.
- `like` is a menu, not a rule. Variety still wins: a liked effect joins the mix, it does not take
  over a song.
- When they correct you, update both files in the same turn, then re-read the whole set before the
  next change.
