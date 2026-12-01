# MY EARTH 0.10.60 candidate (113)
Exact reference: 0.10.59 (112), commit a8e30559a72e8c916ecf7cf56daa40d02d5bf5c5.
## Changes
- Precise location request lasts at most 90 seconds, renews during confirmed movement, enters standby after 60 seconds without confirmed movement even without a valid fix. Standby uses balanced location and optional hardware significant-motion sensor, with periodic precise probes (90/180 seconds; 25-second probe). No new location or activity permission.
- Accuracy, timestamps, plausible displacement, reliable speed and coherent movement gate persistent points. Approximate fixes only wake tracking. No correction or deletion of previously stored records. Segments split across standby to avoid invented connections; initial movement during wake can be missed.
- Adaptive vertical timeline responds to measured window changes; date and map viewport preserved across recreation. No two-pane layout.
- Single required low-priority, silent ongoing foreground-service notification; standby label. Android/user notification preferences remain authoritative.
- More compact account card, backup switch with explicit confirmations, scope detail, cloud restore icon. Existing optional integrated timeline backup and local data format unchanged.
- No production Firebase deployment or Play release. Real battery use, GPS accuracy and physical fold transition remain real-device checks. A successful emulator run is not a real-device battery result.
