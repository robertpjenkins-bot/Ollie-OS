#!/bin/bash
# Builds My Recovery (downloads/Ollie-OS-My-Recovery-x86_64.AppImage): this
# folder's my-recovery with the newest Recovery Mode helper from Ollie OS.
#   APPIMAGETOOL=... bash tools/my-recovery/build.sh OUT-DIR
set -euo pipefail
here="$(cd "$(dirname "$0")" && pwd)"
os="$here/../../os"
out=${1:?}
tool=${APPIMAGETOOL:?}
app="$out/MyRecovery.AppDir"
rm -rf "$app"
install -D -m 0755 "$here/my-recovery" "$app/usr/bin/my-recovery"
install -D -m 0755 "$os/profile/airootfs/usr/local/lib/ollie/recovery-helper" "$app/usr/share/my-recovery/recovery-helper"
cat >"$app/AppRun" <<'APPRUN'
#!/bin/sh
# AppImage entry point: My Recovery in a Konsole window, from a copy outside
# the AppImage (root runs the helper, and it goes on after the window closes).
HERE="$(dirname "$(readlink -f "$0")")"
d="$(mktemp -d)"
cp "$HERE/usr/bin/my-recovery" "$HERE/usr/share/my-recovery/recovery-helper" "$d/"
if [ -t 0 ]; then exec bash "$d/my-recovery" "$d/recovery-helper"; fi
exec konsole --hide-menubar -e bash "$d/my-recovery" "$d/recovery-helper"
APPRUN
chmod 0755 "$app/AppRun"
printf '[Desktop Entry]\nType=Application\nName=My Recovery\nComment=The newest Ollie OS, keeping your files, apps and Firefox logins\nExec=my-recovery\nIcon=ollie-recovery\nTerminal=false\nCategories=System;\n' >"$app/my-recovery.desktop"
install -m 0644 "$os/profile/airootfs/usr/share/icons/hicolor/256x256/apps/ollie-recovery.png" "$app/ollie-recovery.png"
ARCH=x86_64 "$tool" --appimage-extract-and-run "$app" "$out/Ollie-OS-My-Recovery-x86_64.AppImage"
rm -rf "$app"
