# 3B implementation notes

Measured verse-level pagination, 32px default, 22–42px steps, queued random segment starts for all-Bible scope, topic pool preserved, actual back-card preview, 65/85px directional thresholds, diagonal rejection, 5.5s return. Oversized verse remains scrollable rather than clipped; sentence-level pagination and speech synchronization deferred to 3D. Browser touch arbitration (touch-action), resize, backwards page entry, daily return position, and animation race cases require real-device validation. No production build performed. No data changes.
