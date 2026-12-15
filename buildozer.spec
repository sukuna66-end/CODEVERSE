[app]
title = CODEVERSE
package.name = codeverse
package.domain = org.codeverse
source.dir = .
source.include_exts = py,png,json,ttf,wav
source.exclude_dirs = tests,tools,screenshots,venv,bin,.buildozer,.github,__pycache__
version = 0.2.0

requirements = python3,kivy==2.3.0,pygments,arabic_reshaper,python-bidi==0.4.2,six

orientation = portrait
fullscreen = 0
icon.filename = %(source.dir)s/assets/icon.png
presplash.filename = %(source.dir)s/assets/presplash.png
android.presplash_color = #0B1020

android.permissions =
android.api = 33
android.minapi = 24
android.ndk = 25b
android.archs = arm64-v8a

p4a.branch = v2024.01.21
android.accept_sdk_license = True
android.allow_backup = False

[buildozer]
log_level = 2
warn_on_root = 1
