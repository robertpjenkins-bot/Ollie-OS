#!/bin/bash
# After run-test.sh: what is on the drive now, then the first account ("alex")
# made in the new Ollie OS with SET-ACCOUNT (as at the first start).
#   bash verify.sh SET-ACCOUNT
set -uo pipefail
RT="$(cd "$(dirname "$0")" && pwd)"
SETACC=$1
read -r L B <"$RT/loops"
M=$RT/m
pass=0 fail=0
ok() { echo "  ok    $1"; pass=$((pass + 1)); }
bad() { echo "  FAIL  $1"; fail=$((fail + 1)); }
check() { local w=$1; shift; if "$@" >/dev/null 2>&1; then ok "$w"; else bad "$w"; fi; }

mkdir -p "$M/top2" "$M/new"
mount -o subvolid=5 "$L" "$M/top2"
echo "== subvolumes:"; btrfs subvolume list "$M/top2" | awk '{print "   " $NF}'
old=$(ls -d "$M/top2"/@old-* 2>/dev/null | head -n 1)
hold=$(ls -d "$M/top2"/@home-old-* 2>/dev/null | head -n 1)
check "the old Ollie OS is kept aside (@old-...)" test -d "$old"
check "the old home is kept aside (@home-old-...)" test -d "$hold/kid/Documents"
check "the old one's fstab uses the old home (before the update)" grep -q "subvol=/${hold##*/}" "$old/etc/fstab"
check "the new one's fstab uses @home" grep -q 'subvol=/@home[ ,]' "$M/top2/@/etc/fstab"
check "the new Ollie OS has no live-USB start-up" bash -c "! test -e '$M/top2/@/etc/mkinitcpio.conf.d/archiso.conf'"
check "the new Ollie OS has the setup account" grep -q '^ollie:' "$M/top2/@/etc/passwd"
check "kid's account is NOT carried over (starts like new)" bash -c "! grep -q '^kid:' '$M/top2/@/etc/passwd'"
check "logs in by itself to the first start" test -f "$M/top2/@/etc/sddm.conf.d/20-autologin.conf"
check "the first start will ask the language" test -f "$M/top2/@/var/lib/ollie/ask-language"
check "no first-start 'done' mark" bash -c "! test -e '$M/top2/@/var/lib/ollie/setup-done'"
K=$M/top2/@home/.ollie-kept
check "kept: kid's story" test -f "$K/kid/Documents/story.txt"
check "kept: kid's own folder (My Lego)" test -f "$K/kid/My Lego/castle.txt"
check "kept: the game save (Flathub app data)" test -f "$K/kid/.var/app/org.example.Game/data/save"
check "kept: Steam's game" test -f "$K/kid/.local/share/Steam/steamapps/common/Game/game.exe"
check "kept: Firefox passwords (logins.json, key4.db)" bash -c "test -f '$K/kid/.mozilla/firefox/abc123.default-release/logins.json' && test -f '$K/kid/.mozilla/firefox/abc123.default-release/key4.db'"
check "kept: Firefox website logins (cookies)" test -f "$K/kid/.mozilla/firefox/abc123.default-release/cookies.sqlite"
check "NOT kept: settings (.config)" bash -c "! test -e '$K/kid/.config'"
check "NOT kept: Firefox history and settings" bash -c "! test -e '$K/kid/.mozilla/firefox/abc123.default-release/places.sqlite' && ! test -e '$K/kid/.mozilla/firefox/abc123.default-release/prefs.js'"
check "start-up menu: Ollie OS (before the update)" grep -q "${old##*/}" "$M/root/boot/loader/entries/ollie-before-update.conf"
check "start-up partition: the new kernel" test -s "$M/root/boot/vmlinuz-linux"

echo "== the first start: making the account alex"
mount -o subvol=@ "$L" "$M/new"
mount -o subvol=@home "$L" "$M/new/home"
mount -t proc proc "$M/new/proc"; mount --rbind /dev "$M/new/dev"; mount -t tmpfs tmpfs "$M/new/run"
install -m 0755 "$SETACC" "$M/new/usr/local/bin/ollie-set-account"
mkdir -p "$M/new/etc/sddm.conf.d"
if printf 'secret1\n' | chroot "$M/new" /usr/local/bin/ollie-set-account alex; then ok "ollie-set-account alex worked"; else bad "ollie-set-account alex worked"; fi
A=$M/new/home/alex
check "alex has kid's story" test -f "$A/Documents/story.txt"
check "alex has kid's folder" test -f "$A/My Lego/castle.txt"
check "alex has the game save" test -f "$A/.var/app/org.example.Game/data/save"
check "alex has Steam's game" test -f "$A/.local/share/Steam/steamapps/common/Game/game.exe"
check "alex has the Firefox logins" test -f "$A/.mozilla/firefox/abc123.default-release/logins.json"
check "they are alex's" bash -c "[[ \$(stat -c %U '$A/Documents/story.txt') == alex && \$(stat -c %U '$A/.mozilla/firefox/abc123.default-release/key4.db') == alex ]]"
check "nothing of kid's is left waiting" bash -c "! test -d '$M/new/home/.ollie-kept/kid'"
check "the first start is marked done" test -f "$M/new/var/lib/ollie/setup-done"
umount -R "$M/new"; umount "$M/top2"
echo "== $pass ok, $fail failed"
