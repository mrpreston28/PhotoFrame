# How it works, and what went wrong

## Why not just use...

| Option | Why we didn't |
|---|---|
| The frame's own app (Uhale) | Tied to the maker's cloud, and the frame shipped with a third-party firmware updater (Adups) |
| Stock Android or a newer version | We found no ready-made firmware for this board, and a failed attempt could kill the frame. Its built-in root was enough to replace the software that mattered |
| Kiosk Satellite | The first choice, but it needs Android 7 or later and this frame is stuck on Android 6 |
| Opening Immich to the internet | Puts the whole photo library at risk for the sake of one album |
| [ImmichFrame](https://github.com/immichFrame/ImmichFrame) (we ran it first), [Immich Kiosk](https://github.com/damongolding/immich-kiosk) (we only read up on it) | Both good, with more features. But when we looked (December 2026) neither could play photos stored on the frame with no connection. Kiosk's "offline mode" stores them on the server |

## The server
One Python file, `server/server.py`.

- **Reads one album** through its share link, so it never holds an Immich account or API key. The list is refreshed every 5 minutes. If Immich is down it keeps the last good list and never reports an empty album by mistake.
- **Prepares each picture** at 1280x800 and 800x1280, for a frame lying down or standing up, so the slow chip can fade smoothly.
- **Keeps faces in frame.** YuNet looks for faces at two sizes, for small and close-up faces. The crop is moved so every face stays in, with room for hair and chin. If that's impossible, the whole photo is shown over a blurred, darkened copy. It can only protect faces it detects.
- **Guards the address.** Everything outside `/FRAME_TOKEN/` returns 404. Photo names are scrambled with the token, so Immich's own ids are never shown.
- **Drops root** once it has started.

## The page
- A service worker lets the page open with no network, and Cache Storage holds the photos. Every 5 minutes it adds what's new, then removes what has left the album.
- When the server is updated, the page notices and reloads itself.
- Photos play in random order, each once per round. About one upright photo in three gets the screen to itself; the rest get a random partner. When the frame stands upright, the same goes for landscape photos, stacked in pairs.

## The home app
About 400 lines of Java, no libraries.

- `HomeActivity`: a black page that opens Fully at once. It never relaunches faster than every 3 seconds, in case Fully keeps closing.
- `SliderService`: an invisible strip along the top edge that opens the brightness slider, WiFi button and connection status.
- `Link`: hears from the page how syncing is going, and asks it to check again when the panel is opened. It listens on `127.0.0.1:8098` only, so nothing outside the frame can reach it.
- `Dimmer`: changes brightness only when day turns to night or back, and remembers the level used in each. It uses alarms, so it works offline.

It asks for permission to change settings (brightness), draw over other apps (the slider) and start at boot. It also holds the internet permission, because Android asks for that even to listen on the device itself; the app never connects to anything.

## Problems we hit

| Problem | Cause and fix |
|---|---|
| Frame stuck at the startup screen | We had disabled the only home app. Enable a replacement first. adb still works in this state, so it can be undone |
| Disabling an app didn't last | Android hadn't saved it yet. Wait 15 seconds before restarting |
| "Switch Kiosk Mode off?" box | Fully's `LauncherReplacement` caused it. Its other option, `FakeLauncher`, is a blank white page. That's why there is a home app |
| Public address won't open | Android 6 doesn't trust Let's Encrypt. Install ISRG Root X1 |
| Offline start stuck on "Loading" | Turn off Fully's **Wait for Network Connection** |
| Side-by-side photos were solid green | The graphics chip can't show pictures merged on a canvas. The page places two images next to each other instead |
| Old bugs came back after an offline start | If the server was updated while the frame was off, the frame loaded the new page but kept the old one in its offline copy. The page now checks its saved copy and replaces it when out of date |
| Server hung at startup | Python's web server does a reverse DNS lookup that can hang once Tailscale manages DNS. The server skips it |
| New server version didn't show | Restarting a container keeps the old image. Recreate it |
| Swiping down did nothing | The maker removed Android's own pull-down panel, so we made one |
| On-screen buttons never appeared | Their swipe strip was only 10 pixels tall |
| Clock says 1969 after a power cut | It has no working clock until it gets online. Dimming treats an unknown time as day, so it is never stuck dark |
| Backup checksums didn't match | On this frame, `su 0 cat ... \| sha1sum` gave wrong results. Use `su 0 sha1sum` on the partition itself |

## Not tested
- Restoring the firmware backup
- Replaying the whole setup guide from start to finish. Each step was done on one frame, though not always in this exact order
- Other frame models
- Running for months at a time
