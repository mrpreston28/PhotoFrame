# Setup guide

Part 1 is the server, Part 2 the frame. Do the server first, so there is something to show.

**You need**
- An Immich server, and Docker on a machine that can reach it (Unraid steps are included)
- A free Tailscale account
- A PC with [adb](https://developer.android.com/tools/releases/platform-tools) and a USB cable to the frame
- Git Bash on Windows, or any Linux/macOS terminal

---

# Part 1: the server

## 1. Share the album
In Immich, create a share link for the album. The **share key** is the part after `/share/` in the link.

## 2. Make a frame token
This is the password in the frame's web address. At least 24 characters:

    openssl rand -hex 24

Anyone with the full address can see the album, so never post it.

## 3. Build and run

    cd server
    cp config.example.env config.env      # fill in the three values
    docker build -t photo-frame .
    docker run -d --name photos --restart unless-stopped -p 8099:8099 --env-file config.env photo-frame

| Setting | Meaning |
|---|---|
| `IMMICH_URL` | Immich's address on your network, such as `http://YOUR-SERVER-IP:2283` |
| `SHARE_KEY` | From step 1 |
| `FRAME_TOKEN` | From step 2 |
| `FILL` | `auto` (default): fill the screen if no face is lost and at least 70% of the photo stays. `crop`: fill whenever faces allow. `fit`: never trim. `bars`: never trim, black bars |
| `PAIR` | `1` (default): two photos may share the screen. `0`: one at a time |
| `SECONDS_PER_PHOTO` | `20` by default |

### On Unraid instead
Copy the `server` folder to `appdata/photo-frame` and run `docker build -t photo-frame /mnt/user/appdata/photo-frame` in the terminal. Then **Docker > Add Container**:

| Field | Value |
|---|---|
| Name / Repository | `photos` / `photo-frame` |
| Network Type | bridge |
| Port | container 8099, host 8099 |
| Variables | `IMMICH_URL`, `SHARE_KEY`, `FRAME_TOKEN`, plus any optional ones |
| Path | container `/config`, host `/mnt/user/appdata/photos` (keeps the Tailscale sign-in) |

Leave **Use Tailscale** off for now. Unraid may show "not available" for updates; that is normal for a locally built image.

## 4. Check it at home
Open `http://YOUR-SERVER-IP:8099/FRAME_TOKEN/` with your real token. **Keep the last slash.** Photos should appear. Without the token the server just says "not found".

## 5. Make it reachable from anywhere
Tailscale Funnel gives the server a public HTTPS address without opening ports on your router. The frame doesn't need Tailscale.

- **Unraid:** edit the container, turn **Use Tailscale** on, hostname `photos`, Tailscale Serve = **Funnel**, Serve Port `8099`, Apply. Open the container log and follow the sign-in link. If the log stops at "Enabling Funnel!", run this and open the link it prints:

      docker exec photos timeout 20 tailscale funnel --bg 8099

- **Other machines:** install Tailscale on the Docker host, then run `tailscale funnel --bg 8099`. (We used the Unraid way; this one is untested.)

Then, in the Tailscale admin page, **disable key expiry** for this machine. Otherwise new photos stop arriving after about six months.

Open `https://YOUR-NAME.YOUR-TAILNET.ts.net/FRAME_TOKEN/` on a phone with WiFi off. If photos show up, the server is done.

## Updating later
Rebuild the image, then recreate the container (`docker rm -f photos` and the `run` command again, or **Edit > Apply** on Unraid). A plain restart keeps the old version.

---

# Part 2: the frame

Run the commands from the top folder of this repository. In Git Bash on Windows, first run:

    export MSYS_NO_PATHCONV=1

## 1. Connect and check
Plug the frame into the PC by USB.

    adb devices
    adb shell getprop ro.build.display.id
    adb shell "su -c id"

The last one must show `uid=0(root)`. Without root, stop here: the certificate and home app steps won't work.

## 2. Back up the firmware

    bash frame/backup-firmware.sh

It copies about 1.5 GB and only reads from the frame. Keep a second copy somewhere. Restoring is untested; a frame that no longer starts would need Rockchip's USB recovery mode and an RK3126 loader file.

## 3. Join WiFi
Use the frame's own menus while they are still there. Later, the pull-down WiFi button does this.

## 4. Install the apps

| App | Where | SHA-256 |
|---|---|---|
| Fully Kiosk Browser **1.61.4** (the version we used; newer ones don't support Android 6) | [fully-kiosk.com](https://www.fully-kiosk.com/files/2026/10/Fully-Kiosk-Browser-v1.61.4.apk) | `42df2da1ef35074611159e1b07c7d16a442ba72079b652d1dd7d5168aa43dec7` |
| VirtualSoftKeys 0.2.0 | [F-Droid](https://f-droid.org/repo/tw.com.daxia.virtualsoftkeys_10.apk) | `906da7b19525db9424118a057bed3bd26cbbc3d0d14e5fdcfc1d3369f854dfe7` |

    adb install Fully-Kiosk-Browser-v1.61.4.apk
    adb install tw.com.daxia.virtualsoftkeys_10.apk
    adb install home-app/photo-frame-home.apk
    adb shell appops set com.photoframe.home WRITE_SETTINGS allow
    adb shell appops set com.photoframe.home SYSTEM_ALERT_WINDOW allow

If Android asks which home app to use along the way, choose the original one for now.

## 5. Add the missing certificate
Android 6 is too old to trust Let's Encrypt, which Tailscale uses, so the address won't open without this:

    adb push frame/isrgrootx1.pem /data/local/tmp/6187b673.0
    adb shell "su -c 'mount -o remount,rw /system; cat /data/local/tmp/6187b673.0 > /system/etc/security/cacerts/6187b673.0; chmod 644 /system/etc/security/cacerts/6187b673.0; mount -o remount,ro /system'"

Restart the frame.

## 6. Set up Fully
Open Fully on the frame and set:

| Setting | Value |
|---|---|
| Start URL | Your full `https://` address, with the token and last slash |
| Launch on Boot | On |
| Auto reload after a page error | 30 seconds |
| Auto Reload on Network Reconnect | On |
| Wait for Network Connection (Web Browsing Settings) | **Off**, or it won't start offline |
| Status bar, navigation bar, action bar | Off |
| Keep Screen On | On |
| Kiosk Mode | Off |

To avoid typing the long address on the frame, open the Start URL box and send it from the PC:

    adb shell input text 'https://YOUR-NAME.YOUR-TAILNET.ts.net/FRAME_TOKEN/'

Use Fully's screens for all of this. Editing its settings file directly reset the app when we tried it.

Photos should now be playing. Leave it on for a few minutes so it can save the album.

## 7. On-screen buttons
The frame has no Back or Home button.

    adb shell appops set tw.com.daxia.virtualsoftkeys SYSTEM_ALERT_WINDOW allow
    adb shell settings put secure enabled_accessibility_services tw.com.daxia.virtualsoftkeys/tw.com.daxia.virtualsoftkeys.service.ServiceFloating
    adb shell settings put secure accessibility_enabled 1

Open VirtualSoftKeys, set **Disappear** to 5s and drag **Gesture height** to about three quarters. The default swipe strip is only 10 pixels tall and very easy to miss. Portrait and landscape have separate settings, so turn the frame and set the height both ways up.

## 8. Make ours the home app (do this last)
**A frame with no working home app hangs at the startup screen.** So first check that ours opens the slideshow:

    adb shell am start -n com.photoframe.home/.HomeActivity

Only if photos appear, switch over:

    adb shell "su -c 'pm disable de.ozerov.fully/.FakeLauncher'"
    adb shell "su -c 'pm disable de.ozerov.fully/.LauncherReplacement'"
    adb shell "su -c 'pm disable com.zeasn.frame'"
    adb shell "su -c 'pm disable com.adups.fota'"

`com.zeasn.frame` is the original Uhale app, `com.adups.fota` the third-party firmware updater.

Press Home and check that the photos come back:

    adb shell input keyevent 3

**Wait 15 seconds, or the changes are lost**, then restart with `adb reboot`. Photos should be back in under a minute.

**If it hangs**, adb still works over USB. Bring the original back:

    adb shell "su -c 'pm enable com.zeasn.frame'"

## 9. Boot message (optional)

    python -m pip install pillow
    python frame/make_bootanimation.py "Loading your" "family photos..."
    adb push bootanimation.zip /data/local/tmp/ba.zip
    adb shell "su -c 'cat /data/local/tmp/ba.zip > /data/local/bootanimation.zip; chmod 644 /data/local/bootanimation.zip'"

On Linux or macOS, add `--font` with the path to a bold font. The original animation isn't touched; delete `/data/local/bootanimation.zip` to get it back.

## 10. Night dimming (optional)
Out of the box it dims to brightness 13 (of 255) from 9 PM to 7 AM. To change that, give the times in minutes after midnight:

    adb shell am broadcast -n com.photoframe.home/.Dimmer --ei from 1260 --ei to 420 --ei level 13

## 11. Test before giving it away
- [ ] Turn the frame upright and back, and check that the photos refit the screen each time
- [ ] Turn the WiFi off, restart the frame, and check that photos still play
- [ ] Join a different network using the pull-down WiFi button
- [ ] Leave it running overnight
- [ ] Add a photo in Immich and wait for it to appear

---

# Using the frame

| To | Do this |
|---|---|
| See the previous or next photo | Tap the left or right third |
| Pause or continue | Tap the middle. It continues by itself after 30 minutes |
| Change brightness | Swipe down from the top edge. Your level is remembered, separately for day and night |
| Join another WiFi | Swipe down from the top edge, tap **Wi-Fi** |
| Show Back, Home and Recents | Swipe up from the bottom edge |

On a PC, the arrow keys and space bar work too, and a double-click in the middle goes full screen.

# Undoing it
In this order, over USB:

    adb shell "su -c 'pm enable com.zeasn.frame'"
    adb shell "su -c 'pm enable com.adups.fota'"     # only if you want the updater back
    adb uninstall com.photoframe.home
    adb uninstall tw.com.daxia.virtualsoftkeys
    adb uninstall de.ozerov.fully
    adb shell settings put secure accessibility_enabled 0
    adb shell "su -c 'rm /data/local/bootanimation.zip'"

Wait 15 seconds before restarting.

# Building the home app yourself
The included APK is ready to use. To change it, unzip these anywhere (nothing needs installing):

- [JDK 17](https://adoptium.net)
- [Android 6.0 platform](https://dl.google.com/android/repository/platform-23_r03.zip)
- Android build tools 34 for [Windows](https://dl.google.com/android/repository/build-tools_r34-windows.zip). The script was only run on Windows, in Git Bash

Then:

    bash home-app/build.sh JDK_FOLDER PLATFORM_FOLDER BUILD_TOOLS_FOLDER

The first build creates `home-app/frame.keystore`, your own signing key. Keep it, and don't publish it. Android won't update the included APK with one signed by a different key, so enable the original app (`pm enable com.zeasn.frame`) and uninstall ours before switching to your build.
