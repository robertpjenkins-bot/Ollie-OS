#!/bin/bash
# Real test of My Recovery: a pretend installed Ollie OS (btrfs @ and @home,
# a FAT /boot with systemd-boot's entry), a person "kid" with files, settings,
# a game save and Firefox logins, then My Recovery run as kid (answering YES),
# then the first account "alex" made in the new Ollie OS.
#   bash run-test.sh ISO TOOLDIR(my-recovery + recovery-helper) SET-ACCOUNT
set -euo pipefail
RT="$(cd "$(dirname "$0")" && pwd)"
ISO=$1 TOOL=$2 SETACC=$3
M=$RT/m
img=$RT/disk.img boot=$RT/boot.img
rm -f "$img" "$boot"
truncate -s 40G "$img"; mkfs.btrfs -q -L OLLIE_ROOT "$img"
truncate -s 600M "$boot"; mkfs.ext4 -q -L OLLIE_BOOT "$boot"
L=$(losetup -f --show "$img"); B=$(losetup -f --show "$boot")
echo "$L $B" >"$RT/loops"
mkdir -p "$M/top" "$M/root"
mount "$L" "$M/top"; btrfs subvolume create "$M/top/@" >/dev/null; btrfs subvolume create "$M/top/@home" >/dev/null; umount "$M/top"
mount -o subvol=@,compress=zstd:3 "$L" "$M/root"
# (This test machine's kernel cannot open ISO files: its /arch is unpacked.)
rm -rf "$RT/isox"; mkdir -p "$RT/isox"
xorriso -osirrox on -indev "$ISO" -extract /arch "$RT/isox/arch" >/dev/null 2>&1
echo "== the old Ollie OS (unpacking)"
unsquashfs -q -f -d "$M/root" "$RT/isox/arch/x86_64/airootfs.sfs" >/dev/null
mount -o subvol=@home,compress=zstd:3 "$L" "$M/root/home"
mount "$B" "$M/root/boot"
cp "$RT/isox/arch/boot/x86_64/vmlinuz-linux" "$M/root/boot/"
cp "$RT/isox/arch/boot/x86_64/initramfs-linux.img" "$M/root/boot/"
ru=$(blkid -s UUID -o value "$L"); bu=$(blkid -s UUID -o value "$B")
mkdir -p "$M/root/boot/loader/entries"
printf 'title   Ollie OS\nlinux   /vmlinuz-linux\ninitrd  /initramfs-linux.img\noptions root=UUID=%s rootflags=subvol=@ rw quiet splash\n' "$ru" >"$M/root/boot/loader/entries/ollie.conf"
printf 'UUID=%s / btrfs rw,noatime,compress=zstd:3,subvol=/@ 0 0\nUUID=%s /home btrfs rw,noatime,compress=zstd:3,subvol=/@home 0 0\nUUID=%s /boot ext4 rw,relatime 0 2\n' "$ru" "$ru" "$bu" >"$M/root/etc/fstab"
# As the installer leaves it: no live-USB parts.
rm -f "$M/root/etc/mkinitcpio.conf.d/archiso.conf" "$M/root/etc/systemd/system/multi-user.target.wants/ollie-live-setup.service"
for d in proc sys dev run; do mkdir -p "$M/root/$d"; done
mount -t proc proc "$M/root/proc"; mount --rbind /sys "$M/root/sys"; mount --rbind /dev "$M/root/dev"; mount -t tmpfs tmpfs "$M/root/run"
cp /etc/resolv.conf "$M/root/etc/resolv.conf" 2>/dev/null || true
install -D -m 0644 /root/.ccr/ca-bundle.crt "$M/root/etc/ssl/ccr-ca.pem"

echo "== the people: ollie (setup account), kid (with their things)"
chroot "$M/root" useradd -m -G wheel -s /bin/bash ollie
chroot "$M/root" useradd -m -G wheel,video,audio,input,storage -s /bin/bash kid
chroot "$M/root" passwd -d kid >/dev/null
k=$M/root/home/kid
mkdir -p "$k"/{Documents,Pictures,Desktop,Downloads,"My Lego"} "$k/.config/kdedefaults" "$k/.var/app/org.example.Game/data" \
    "$k/.local/share/Steam/steamapps/common/Game" "$k/.mozilla/firefox/abc123.default-release" "$k/.local/share/applications"
echo "a story" >"$k/Documents/story.txt"; echo "cat" >"$k/Pictures/cat.png"; echo "lego" >"$k/My Lego/castle.txt"
echo "BreezeLight" >"$k/.config/kdedefaults/kdeglobals"; echo "level 7" >"$k/.var/app/org.example.Game/data/save"
echo "game" >"$k/.local/share/Steam/steamapps/common/Game/game.exe"
printf '[Profile0]\nName=default-release\nIsRelative=1\nPath=abc123.default-release\nDefault=1\n' >"$k/.mozilla/firefox/profiles.ini"
for f in logins.json key4.db cookies.sqlite places.sqlite prefs.js compatibility.ini; do echo "$f" >"$k/.mozilla/firefox/abc123.default-release/$f"; done
cp "$ISO" "$k/Downloads/"
chroot "$M/root" chown -R kid:kid /home/kid
mkdir -p "$M/root/tmp/mr"; cp "$TOOL"/my-recovery "$TOOL"/recovery-helper "$M/root/tmp/mr/"; chmod 0755 "$M/root/tmp/mr"/*
mkdir -p "$M/root/run/user/1001"; chroot "$M/root" chown kid:kid /run/user/1001
# TEST ONLY stand-in for the kernel's ISO support: an *.iso "mounted" shows its
# unpacked copy (bound in at /var/tmp/isox); every other mount is the real one.
mkdir -p "$M/root/var/tmp/isox"; mount --bind "$RT/isox" "$M/root/var/tmp/isox"
cat >"$M/root/usr/local/bin/mount" <<'SHIM'
#!/bin/bash
for a in "$@"; do case "$a" in *.iso) exec /usr/bin/mount --bind /var/tmp/isox "${@: -1}" ;; esac; done
exec /usr/bin/mount "$@"
SHIM
chmod 0755 "$M/root/usr/local/bin/mount"

echo "== My Recovery, as kid (answering YES)"
set +e
echo YES | chroot --userspec=kid:kid "$M/root" /usr/bin/env -i HOME=/home/kid USER=kid LOGNAME=kid PATH=/usr/local/bin:/usr/bin:/bin \
    XDG_RUNTIME_DIR=/run/user/1001 TERM=dumb HTTPS_PROXY="${HTTPS_PROXY:-}" https_proxy="${https_proxy:-${HTTPS_PROXY:-}}" \
    CURL_CA_BUNDLE=/etc/ssl/ccr-ca.pem bash -c 'cd ~ && bash /tmp/mr/my-recovery /tmp/mr/recovery-helper' 2>&1 | tee "$RT/my-recovery.out" | grep -v '^#' | tail -40
rc=${PIPESTATUS[1]}
set -e
echo "== My Recovery ended with $rc"
echo "== the helper's log"; tail -15 "$M/root/var/log/ollie-recovery.log" 2>/dev/null || true
