# Public merchant sound references

Source: https://abibuilder.com/merchant (downloaded 2026-12-21).

This local supplement contains pickup and drop actions for the ten sound groups that contain red-quality items in the website's merchant catalog. It does not replace the original root-level WAV templates. The catalog is a merchant pool, not an exhaustive list of game items.

Each manifest entry records the public OGG URL, SHA-256 of that downloaded OGG (ogg_sha256), SHA-256 of the converted PCM WAV (wav_sha256), the website group, and the application result key. Conversion used soundfile 0.14.0 to 16-bit PCM at the original 48 kHz / stereo format; the deployed application reads PCM with the Python standard library.

Validation uses these public clips with gain, timing, and synthetic-noise changes, plus the other 56 website actions as negative controls. It does not establish recognition accuracy in live Farm or TV Station matches.
