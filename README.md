# Euphro WF133 photo frame + Immich

Turns a cheap Android WiFi photo frame into a display for an [Immich](https://immich.app) album. The frame can sit on **a completely different network** from the Immich server (a relative's house, for example), needs no VPN on their side, and keeps playing when the internet goes down.

> **Tested on one frame only.** Everything here runs on our Euphro WF133, but nobody has followed the guide from start to finish on a fresh one yet. Back up the firmware first, and expect differences on other models.

## Why it was built this way

The frame is stuck on **Android 6**. We found no newer firmware for it, and the first choice, Kiosk Satellite, needs Android 7 or later. So this project uses an older Fully Kiosk Browser that still runs on Android 6, a small slideshow server that does the heavy work, and a tiny home app for the rest.

Two ready-made Immich slideshows are worth a look first:

- **[ImmichFrame](https://github.com/immichFrame/ImmichFrame)**: we had this running before building our own.
- **[Immich Kiosk](https://github.com/damongolding/immich-kiosk)**: we only read up on this one.

Both have more features than this project. We didn't use them because, when we looked in December 2026, neither could keep playing from photos stored on the frame when the internet is down. If your frame will always be online, or runs a newer Android, one of these may be all you need.

## What it does

- Shows one Immich shared album. Add a photo in Immich and it appears on the frame by itself, usually within 10 minutes.
- Saves every photo on the frame, so it plays and even starts up with no internet.
- Fills the screen without cutting off faces. If a crop would lose a face, the whole photo is shown over a blurred background.
- Works lying down or standing up, and switches by itself when the frame is turned.
- Shows upright photos side by side, or landscape photos stacked when the frame stands upright, with new random partners each time through the album.
- Tap left or right for the previous or next photo, or the middle to pause.
- Swipe down for a brightness slider, a WiFi button, and a line that says whether the frame is connected, downloading new photos or offline. No PC is needed to join a new network.
- Dims itself at night.
- Goes straight to the photos after a power cut, and whenever Home or Back is pressed.
- Replaces the frame's original app and turns off its third-party firmware updater.

## How it fits together

```
Immich album ──share link──> slideshow server ──Tailscale Funnel──> internet ──> frame
(home network)               (Docker, home network)  (public HTTPS)              Fully Kiosk Browser + small home app
```

Only the slideshow server is reachable from outside, and only at an address containing a long secret token. Immich itself stays private.

## Hardware

| | |
|---|---|
| Frame | Euphro WF133, 13.3", 1280x800 |
| Chip | Rockchip RK3126, 1 GB RAM |
| System | Android 6.0.1, build `D101_WF133_20250808`, WebView 106, root (`su`) already included |
| Original app | Uhale (`com.zeasn.frame`) |
| Sensors | Touch and motion only. Android lists a light sensor, but there isn't one |

Other Android frames may work, but the package names, partitions and root access will differ. The server also works with any modern browser, though pictures are prepared for 1280x800 and 800x1280.

## Start here

1. **[Setup guide](docs/SETUP.md)**: every step, from an empty server to a finished frame.
2. **[How it works, and what went wrong](docs/HOW-IT-WORKS.md)**: design choices, problems we hit and their fixes.

## What's in here

| Folder | Contents |
|---|---|
| `server/` | The slideshow server: one Python file, its Dockerfile and the face detection model |
| `home-app/` | Small Android home app: opens the slideshow, brightness slider, WiFi button, night dimming. Source, build script and ready-made APK |
| `frame/` | Firmware backup script, boot message maker, and the certificate Android 6 is missing |
| `docs/` | The guides |

Not included, on purpose: the manufacturer's firmware (back up your own), the third-party apps (linked in the guide), and any keys or addresses.

## Before you start

**This can leave a frame stuck at its startup screen.** Follow the order in the guide, make the backup first, and keep USB connected until the end. Restoring the firmware backup has never been tested. You do this at your own risk.

## Credits

- [Immich](https://immich.app), [Tailscale](https://tailscale.com), [Fully Kiosk Browser](https://www.fully-kiosk.com)
- [VirtualSoftKeys](https://github.com/DaxiaK/VirtualSoftKeys) (Apache 2.0) for the on-screen buttons
- [YuNet](https://github.com/opencv/opencv_zoo/tree/main/models/face_detection_yunet) face detection model from OpenCV Zoo (MIT), included as `server/yunet.onnx` with its license in `server/yunet-LICENSE.txt`
- ISRG Root X1 certificate from [Let's Encrypt](https://letsencrypt.org/certificates/)

This is an independent project, not connected with Euphro, Uhale, Immich or any of the above.

## License

MIT, see [LICENSE](LICENSE). The YuNet model has its own MIT license, linked above. The apps you download separately have their own terms.
