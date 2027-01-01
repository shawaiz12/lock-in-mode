# The buddy's rig (ADR 0038, 0039, 0040)

Mr. Locked-In and Ms. Locked-In, drawn in code. The same files make the model sheet
(canvas "Lock In Mode — Character model sheet") and the app's drawings, so they can't drift.

| File | What it draws |
| --- | --- |
| `chibi.py` | The parts, the faces, the front view, the build stages (`stage(n, path, who)`) |
| `chibi_views.py` | 3/4, side and back views (`who=`) |
| `chibi_poses.py` | Jointed side poses: push-up, plank, squat, the nap |
| `chibi_anim.py` | The seven animated states as layers + keyframes (`STATES`) |
| `export_app.py` | Turns the Home loops and the celebrations into data for the app |
| `parts.py` | Cuts a drawing wherever something moves, so a phone paints each part once (ADR 0064) |
| `export_site.py` | The waitlist page's two buddies (`backend/.../web/static/buddy-*.svg`, ADR 0040) |

Plain Python 3.12+, no packages. To change the art:

1. Change the rig (keep the bible's rules: `lock-in-mode/character-bible.md`).
2. From the repo root: `python3 art/character/export_app.py`
3. It rewrites `mobile/src/features/buddy/art/` (62 JSON files + `index.ts`). Commit those
   with the rig change. Never edit them by hand.
4. `cd mobile && npm run check`: the tests compare the app's maths with the rig's.
5. If the idle loop changed: `python3 art/character/export_site.py` too (the page's test
   re-runs it and fails until the files match).

`python3 art/character/chibi_anim.py her` writes every state as an animated SVG into
`art/character/out/anim-her/` (open one in a browser to watch it; `out/` isn't committed).
