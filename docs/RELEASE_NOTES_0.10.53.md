# MY EARTH v0.10.53 (106)

- Optional initial setup for new installs after language and nickname.
- Google sign-in uses the existing account restore path, with a separate opt-in for cloud map-cell backup.
- Precise location permission can be granted before recording; recording starts only on an explicit Start recording action.
- Optional reboot auto-resume reuses the existing disclosure and OS permission settings. Its ready status reflects actual permissions.
- Users may skip any optional setup. Completion is stored locally; existing installations bypass onboarding.
- The 0.10.52 location and backup privacy scope, application ID, signing configuration, R8, track database and rendering are unchanged.
- Real Google authentication still needs a Play-installed device with a real Google account; automated tests exercise chooser cancellation, not real account credentials.
