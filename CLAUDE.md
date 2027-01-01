# Working on this repository

- `README.md` explains the app and `ARCHITECTURE.md` the code. Edit `app/template.html`, never `docs/` by hand, then rebuild with `python -m skigraph.export <area>`.
- **Keep the welcome page up to date.** Work that adds a major feature also updates the welcome film, in the same pull request. Major means a first-time visitor would choose the app for it, such as a new kind of question, season or activity. Smaller additions (a button, a filter, a new map symbol, more areas) stay out, so the film remains about a minute long. If a stop shows something that changed or went away, fix that stop. Say in the pull request what you chose. How to add a stop: "Welcome page" in `ARCHITECTURE.md`.
- **Translate new texts.** The app is in 24 languages. After adding or changing a `tr()` text, run `python -m skigraph.langs` and fill in `app/lang/*.json` in the same pull request. See "Languages" in `ARCHITECTURE.md`.
