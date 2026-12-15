# CODEVERSE (prototype)

Install:  `py -3.12 -m venv venv`, `venv\Scripts\activate`, `pip install -r requirements.txt`
Play:     `python main.py`   (Esc = back)
Tests:    `python -m unittest discover -s tests -t .`
UI tests: `python tools/ui_smoke.py` (screenshots of every screen, both languages)
          `python tools/ui_flow_test.py` (drives the real UI: solve mission, lab, language)

Layout: `codeverse/` engine (i18n, validator, sandbox, hints, progress, achievements, daily, audio),
`ui/` Kivy widgets and screens, `locales/` UI text, `content/<language>/` curriculum,
`assets/` fonts (Vazirmatn, SIL OFL) and generated audio (`tools/make_audio.py`).
