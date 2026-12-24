#!/bin/bash
# Copy the frame's original firmware to this PC over USB. Only reads from the frame. Needs adb and a rooted frame.
# Usage: ./backup-firmware.sh [FOLDER]     (about 1.5 GB; the user-data partition is skipped)
set -e
export MSYS_NO_PATHCONV=1   # stops Git Bash on Windows from rewriting /dev/... paths
OUT="${1:-firmware-backup}"; mkdir -p "$OUT"; cd "$OUT"
adb shell 'for p in 1 2 3 4 5 6 7 8 9 10 11 12 13; do echo "p$p start=$(cat /sys/block/mmcblk0/mmcblk0p$p/start) sectors=$(cat /sys/block/mmcblk0/mmcblk0p$p/size)"; done' </dev/null | tr -d '\r' | tee layout.txt
FIRST=$(sed -n 's/^p1 start=\([0-9]*\) .*/\1/p' layout.txt)
[ -n "$FIRST" ] || { echo "Could not read the partition layout. Is the frame connected?"; exit 1; }
adb exec-out "su 0 dd if=/dev/block/mmcblk0 bs=512 count=$FIRST 2>/dev/null" </dev/null > 00_bootloader_area.img
for x in ${PARTS:-1:uboot 2:misc 3:resource 4:kernel 5:boot 6:recovery 7:backup 8:cache 9:metadata 10:kpanic 11:system 12:radical_update}; do
  n=${x%%:*}; f="p${n}_${x##*:}.img"
  adb exec-out "su 0 cat /dev/block/mmcblk0p$n" </dev/null > "$f"
  want=$(( $(sed -n "s/^p$n start=.* sectors=//p" layout.txt) * 512 )); got=$(wc -c < "$f")
  [ "$want" -eq "$got" ] || { echo "$f is the wrong size ($got, expected $want)"; exit 1; }
  # Hash on the frame directly: piping "su 0 cat" into sha1sum gave wrong results on this model.
  dev=$(adb shell "su 0 sha1sum /dev/block/mmcblk0p$n" </dev/null | cut -c1-40); pc=$(sha1sum < "$f" | cut -c1-40)
  if [ "$dev" = "$pc" ]; then echo "$f matches"; else echo "$f differs (normal for system, cache and metadata: Android is using them)"; fi
done
sha1sum *.img > SHA1SUMS.txt
echo "Done. Keep a second copy somewhere else."
