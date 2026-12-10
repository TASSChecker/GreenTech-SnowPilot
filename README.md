# GreenTech SnowPilot

External visual navigation assistant for the GreenTech RP (CRMP / SA-MP) snowplow job.

> Status: early MVP / experimental. This project does not read or modify GTA/SA-MP process memory, inject code, send game inputs, or bypass anti-cheat.

## What it can do

- Capture a user-selected region of the game screen.
- Detect a configurable checkpoint marker by its on-screen color.
- Show the marker's screen-relative direction and tracking status in a small always-on-top window.
- Let the player keep full control of steering, throttle, and braking.

## Important limitation

A clean official client does not expose checkpoint world coordinates to an external desktop app. A screenshot only provides a 2D screen position, not reliable world coordinates or route geometry. Therefore the first version is a visual marker tracker, not a coordinate-reading autopilot. Distance and automatic driving are intentionally not claimed or implemented.

## Run from source

1. Install 64-bit Python 3.11 or newer.
2. Run `python -m pip install -r requirements.txt`.
3. Run `python main.py`.
4. Use a windowed or borderless game mode so the desktop overlay can remain visible.
5. Select the game-screen region and tune the marker color threshold to match the checkpoint appearance.

## Windows EXE

Every push to `main` and every version tag builds a standalone Windows executable with GitHub Actions. Download it from the workflow run's **Artifacts** section. A tagged release workflow can also publish a release asset.

## Safety / compatibility

Use only where external visual overlays are permitted by the server rules. Check GreenTech RP rules before use. The application is an informational overlay and does not automate gameplay.

## License

MIT. See [LICENSE](LICENSE).
