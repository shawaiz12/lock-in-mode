# Google Play graphics (ADR 0060)

Upload in this order. Google's rules: no "best", "new", "free" or prices, no "download now", no
claims about ranking, captions under 20% of the picture, the app's own screen first, and nothing
that looks made for children (the app is for adults), so the buddy comes last.

| File | Where | Alt text |
|---|---|---|
| `icon-512.png` | App icon | |
| `feature-graphic.png` | Feature graphic | Lock In Mode: a workout plan made for you, with a person doing a barbell squat |
| `phone-1.png` | Phone screenshot 1 | A workout built from your goal, place, days, time and sore areas |
| `phone-2.png` | 2 | A finished workout with new bests and the heavier weights planned for next time |
| `phone-3.png` | 3 | A set of dumbbell bench press with its weight, reps and a demo of the move |
| `phone-4.png` | 4 | Choosing home or gym, and the equipment you have |
| `phone-5.png` | 5 | Choosing how many workouts fit this week, with a push pull legs plan suggested |
| `phone-6.png` | 6 | Changing the sets, reps and rest of an exercise |
| `phone-7.png` | 7 | Sets trained this week for each muscle |
| `phone-8.png` | 8 | The home screen with a weekly streak, new bests and all-time totals |

**To change them:** edit the captions or order at the top of `make_store.py` and run
`python3 art/store/make_store.py`. `raw/` holds the app's own screens (the web build, 390 x 800,
light mode) with made-up users. The icon comes from `art/brand/export_icons.py`.
