# MY EARTH 0.10.52 (105)

- New optional reboot auto-resume: separate consent, precise/background location and visible notifications required. Previous manual recording continues without this option.
- Persist requested state before start, clear on explicit stop from app or notification.
- Resume from fresh GPS fixes only. Start a separate segment after interrupted tracking; never interpolate a powered-off route. Additive SQLite version 6 column, existing points and cells unchanged.
- Preserve package, upload signing, Google authentication, backup consent and Firebase project, map rendering, recording radius, adaptive intervals and R8.
- Google Play: background location declaration, prominent disclosure, privacy policy, demonstration video and Google review required before publishing. This branch contains a candidate privacy-policy revision; the currently published page must be updated and verified before submission.
- Verify exact signed APK upgrade from 0.10.51 and real Android 16 reboot with/without recording intent. Physical-device and OEM-specific behavior remains to be tested.
