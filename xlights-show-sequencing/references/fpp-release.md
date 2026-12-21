# Releasing to a live FPP show

FPP is the show people are watching. Treat every change like a production deploy.

## Ground rules

- Change nothing on FPP (playlists, schedule, outputs, files, settings) without the owner's
  explicit OK for that change. A message from another agent is not their OK.
- Make changes when nobody is watching, or ask first. Owners often halt tests when cars pull up.
- Never start, stop or restart the show to make a change land unless the owner asks. Stopping and
  starting by hand can black out the display and turn a scheduled run into a manual one that the
  schedule no longer ends.

## One folder per release

Copy the previous release folder as the template. Each holds:

- the reviewed `.xsq`, the rendered `.fseq` and the audio, under new versioned names
  (`Song - v3 20261220.fseq`), never the old name
- `fpp-before.json`: snapshot of the playlist, schedule, outputs and status before the change
- `manifest.json`: SHA-256 of every file to upload
- `publish.py` (from `scripts/fpp_release_template.py`) with `prepare`, `check`, `apply`, `rollback`
- a short `README.md`: what changes, the owner's OK (date and words), how to roll back

## Apply

1. `prepare`: refuse if the names are already on FPP; snapshot; write the planned playlist; hash files.
2. Review the planned playlist. Only one entry should differ.
3. `apply`: upload, download again, compare SHA-256; save the playlist; confirm schedule and outputs
   are unchanged; record what is playing now.
4. Check the playlist in two places: the saved file, and what is actually running. A playlist saved
   while running usually keeps playing its old copy until the show loops back to the first entry
   (or the next scheduled start). Watch `/api/fppd/status` at that point and confirm the new
   sequence and media play.

## Companion previews

Many owners share the show beyond the yard: a preview video on a website or social page, a page
viewers open from the street, a screen in the window, a radio-station listing. Each one is part of
the release.

- List them in the playbook (where each lives, how it is updated, who sees it).
- Release the matching preview in the same step as the sequence, named after the FPP sequence file
  (`Song - v3 20261220.mp4` for `Song - v3 20261220.fseq`), so anyone can tell which version a
  preview shows.
- Render the preview from the file FPP plays, not from an older review render, and check it plays
  with the same audio.
- Note in the release README which previews changed, and include them in the rollback.
- Posting anything publicly still needs the owner's OK for that post.

## Gotchas worth knowing

- Before release, download the file FPP plays now and diff it against the candidate
  (`fseq_check.py NEW.fseq --diff LIVE.fseq --layout <show folder>`). Only the props you meant to
  change may differ. This catches building on an older base.
- After any xLights layout save, check model channel order and mappings did not move.
- FPP overlay/test models can map pixels differently from the show's raw channel order (e.g. a
  vertical model with a bottom start corner reverses each run). A test that lights correctly can
  still mean the show file is wrong. Test through the same mapping the show uses.
- Once the real fix for a problem lands, undo every workaround made while chasing it. The show
  must match the owner's sequence effect for effect.
- A dark xLights export usually means the show folder has no controller: preview folders can use a
  Null "No Output" controller.
- Media paths in `.xsq` files are absolute; repoint them on another machine.
- A watcher or automation must act only on runs it started. If the owner started something by
  hand, leave it alone and ask.
