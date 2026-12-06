#!/bin/bash
# Go through Ollie OS's first start like a person would, in a virtual machine:
#   1. the Welcome window asks to create a username and password;
#   2. press Create, type a username, type a password twice;
#   3. the login screen appears;
#   4. type the password there, and the desktop opens as the new user.
#
#   os/tests/account-flow.sh qemu ISO OUTDIR
#   os/tests/account-flow.sh vbox ISO OUTDIR
#
# qemu boots the ISO's kernel directly (with the console on a serial log);
# vbox boots the ISO in VirtualBox through its own UEFI boot menu, as a real
# computer would. Each step is checked by reading the screen (tesseract OCR).
# Leaves screenshots (step-*.png), ocr-*.txt, summary.txt and the logs in
# OUTDIR, and exits non-zero if any step failed.
set -uo pipefail

mode="${1:?usage: account-flow.sh qemu|boxes|vbox ISO OUTDIR}"
iso="$(realpath "${2:?}")"
out="$(realpath -m "${3:?}")"
readonly USERNAME=tester PASSWORD=ollie123
mkdir -p "$out"
rm -f "$out"/step-*.png "$out"/ocr-*.txt "$out/summary.txt"

results=()
pass() { results+=("ok    $1"); echo "ok    $1"; }
fail() { results+=("FAIL  $1"); echo "FAIL  $1"; }

# --- The virtual machine -------------------------------------------------------
vm=ollie-test
start_vm() {
    case "$mode" in
    qemu | boxes)
        local boot="$out/bootfiles" entry options accel=tcg cpu=max
        # qemu: a modern PC (q35) with virtio graphics, like the tests always
        # used. boxes: what GNOME Boxes gives an "unknown" system, an older
        # PC (i440fx) with QXL graphics and a 30 GB disk, with everything the
        # system logs copied to the serial log to see why it fails.
        local machine=q35 gfx=(-device virtio-vga) extra=() append=""
        if [[ "$mode" == boxes ]]; then
            machine=pc gfx=(-vga qxl)
            qemu-img create -f qcow2 "$out/disk.qcow2" 30G >/dev/null
            extra=(-drive "file=$out/disk.qcow2,if=virtio")
            # copytoram=y: what archiso does on its own on computers with
            # plenty of RAM (it then lets go of the boot drive), like the
            # Steam Machine.
            append="systemd.journald.forward_to_console=1 copytoram=y"
        fi
        rm -rf "$boot"
        mkdir -p "$boot"
        xorriso -osirrox on -indev "$iso" \
            -extract /arch/boot/x86_64/vmlinuz-linux "$boot/vmlinuz-linux" \
            -extract /arch/boot/x86_64/initramfs-linux.img "$boot/initramfs-linux.img" \
            -extract /loader/entries "$boot/entries" >/dev/null 2>&1
        entry="$(ls "$boot"/entries/*.conf | head -n1)"
        options="$(awk '$1 == "options" {$1 = ""; print substr($0, 2)}' "$entry")"
        if [[ -w /dev/kvm ]]; then accel=kvm cpu=host; fi
        mon="$out/monitor.sock"
        rm -f "$mon"
        qemu-system-x86_64 \
            -machine $machine,accel=$accel -cpu $cpu -smp 2 -m 4096 \
            -kernel "$boot/vmlinuz-linux" -initrd "$boot/initramfs-linux.img" \
            -append "$options console=tty0 console=ttyS0,115200 $append" \
            -cdrom "$iso" "${gfx[@]}" "${extra[@]}" -display none \
            -serial file:"$out/serial.log" \
            -monitor unix:"$mon",server,nowait \
            -nic user,model=virtio-net-pci &
        qemu=$!
        ;;
    vbox)
        sudo VBoxManage unregistervm "$vm" --delete >/dev/null 2>&1 || true
        sudo VBoxManage createvm --name "$vm" --ostype ArchLinux_64 --register >/dev/null
        sudo VBoxManage modifyvm "$vm" --memory 4096 --cpus 2 --firmware efi \
            --graphicscontroller vmsvga --vram 128 --nic1 nat --audio-enabled off \
            --uart1 0x3F8 4 --uartmode1 file "$out/vbox-serial.log" >/dev/null
        sudo VBoxManage storagectl "$vm" --name SATA --add sata --portcount 2 >/dev/null
        sudo VBoxManage storageattach "$vm" --storagectl SATA --port 0 --type dvddrive --medium "$iso" >/dev/null
        sudo VBoxManage startvm "$vm" --type headless
        ;;
    esac
}
stop_vm() {
    case "$mode" in
    qemu | boxes) kill "$qemu" 2>/dev/null || true ;;
    vbox)
        timeout 60 sudo VBoxManage controlvm "$vm" poweroff >/dev/null 2>&1 || true
        sleep 3
        cp "$(sudo VBoxManage showvminfo "$vm" --machinereadable | sed -n 's/^LogFldr="\(.*\)"$/\1/p')/VBox.log" "$out/VBox.log" 2>/dev/null ||
            sudo find /root/VirtualBox\ VMs/"$vm" -name VBox.log -exec cp {} "$out/VBox.log" \; 2>/dev/null || true
        sudo chmod a+r "$out"/* 2>/dev/null || true
        ;;
    esac
}
trap stop_vm EXIT

screenshot() { # screenshot FILE.png
    case "$mode" in
    qemu | boxes)
        local ppm="${1%.png}.ppm"
        printf 'screendump %s\n' "$ppm" | socat - UNIX-CONNECT:"$mon" >/dev/null 2>&1
        sleep 1
        [[ -f "$ppm" ]] && convert "$ppm" "$1" && rm -f "$ppm"
        ;;
    vbox)
        timeout 60 sudo VBoxManage controlvm "$vm" screenshotpng "$1" >/dev/null 2>&1
        sudo chmod a+r "$1" 2>/dev/null
        ;;
    esac
    [[ -s "$1" ]]
}

# Keys. In QEMU through its monitor; in VirtualBox as keyboard scancodes.
press_enter() {
    case "$mode" in
    qemu | boxes) printf 'sendkey ret\n' | socat - UNIX-CONNECT:"$mon" >/dev/null 2>&1 ;;
    vbox) timeout 60 sudo VBoxManage controlvm "$vm" keyboardputscancode 1c 9c ;;
    esac
}
press_escape() {
    case "$mode" in
    qemu | boxes) printf 'sendkey esc\n' | socat - UNIX-CONNECT:"$mon" >/dev/null 2>&1 ;;
    vbox) timeout 60 sudo VBoxManage controlvm "$vm" keyboardputscancode 01 81 ;;
    esac
}
press_meta() { # the Windows key: opens the start menu
    case "$mode" in
    qemu | boxes) printf 'sendkey meta_l\n' | socat - UNIX-CONNECT:"$mon" >/dev/null 2>&1 ;;
    vbox) timeout 60 sudo VBoxManage controlvm "$vm" keyboardputscancode e0 5b e0 db ;;
    esac
}
type_text() { # type_text TEXT (small letters and digits)
    local i c
    case "$mode" in
    qemu | boxes)
        for ((i = 0; i < ${#1}; i++)); do
            c="${1:i:1}"
            printf 'sendkey %s\n' "$c" | socat - UNIX-CONNECT:"$mon" >/dev/null 2>&1
            sleep 0.15
        done
        ;;
    vbox) timeout 60 sudo VBoxManage controlvm "$vm" keyboardputstring "$1" ;;
    esac
}

# Read the screen; wait up to SECONDS for TEXT (a regular expression) to show.
echo 0 >"$out/.count"
read_screen() { # read_screen NAME -> prints the text on the screen
    local png n
    n="$(cat "$out/.count")"
    echo $((n + 1)) >"$out/.count"
    png="$out/step-$(printf %03d "$n")-$1.png"
    screenshot "$png" || return 1
    # A larger, grey picture reads better.
    convert "$png" -colorspace Gray -resize 200% "$out/ocr-in.png" 2>/dev/null
    tesseract "$out/ocr-in.png" - 2>/dev/null | tee "$out/ocr-$(basename "${png%.png}").txt"
}
wait_for() { # wait_for NAME SECONDS REGEX
    local name="$1" secs="$2" re="$3" t
    for ((t = 0; t <= secs; t += 10)); do
        if read_screen "$name" | grep -qiE "$re"; then
            return 0
        fi
        sleep 10
    done
    return 1
}

# --- The steps -----------------------------------------------------------------
start_vm
echo "started the virtual machine ($mode)"

# From the USB, the first start asks the language (Enter: English), then Full
# Ollie OS or Data Saver (Enter: Full), then Ollie AI (Escape: no), then the
# username and password; never
# how to install Ollie OS (the installer already put it on the whole drive).
asked_language=false asked_edition=false asked_ai=false asked_install=false at_welcome=false
for ((t = 0; t <= 420; t += 10)); do
    screen="$(read_screen welcome)"
    if grep -qiE 'Which language' <<<"$screen" && ! $asked_language; then
        asked_language=true
        sleep 2
        press_enter
    elif grep -qiE 'Data Saver' <<<"$screen" && ! $asked_edition; then
        asked_edition=true
        sleep 2
        press_enter
    elif grep -qiE 'want Ollie AI|Ollie AI is a chatbot' <<<"$screen" && ! $asked_ai; then
        asked_ai=true
        sleep 2
        press_escape # No thanks (a test computer has no room for its download)
    elif grep -qiE 'How should Ollie OS go|Take the whole drive' <<<"$screen" && ! $asked_install; then
        asked_install=true
        sleep 2
        press_escape # (it should not ask)
    elif grep -qiE 'Create your username|Welcome to Ollie OS!' <<<"$screen"; then
        at_welcome=true
        break
    fi
    sleep 10
done
if $asked_language; then pass "first start asks the language first"; else fail "first start asks the language first"; fi
if $asked_edition; then pass "then Full Ollie OS or Data Saver (Full picked)"; else fail "then Full Ollie OS or Data Saver (Full picked)"; fi
if $asked_ai; then pass "then whether to have Ollie AI (No picked)"; else fail "then whether to have Ollie AI (No picked)"; fi
if $asked_install; then fail "no install question"; else pass "no install question"; fi
if $at_welcome; then
    pass "then the Welcome window asking to create a username and password"
else
    fail "then the Welcome window asking to create a username and password"
fi

sleep 3
press_enter # Create
if wait_for username 40 'Username'; then pass "Create asks for a username"; else fail "Create asks for a username"; fi

type_text "$USERNAME"
sleep 1
press_enter
if wait_for password 40 "Password for|$USERNAME"; then pass "then asks for a password"; else fail "then asks for a password"; fi

type_text "$PASSWORD"
sleep 1
press_enter
if wait_for again 40 'same password|again'; then pass "then asks for the password again"; else fail "then asks for the password again"; fi

type_text "$PASSWORD"
sleep 1
press_enter
if wait_for allset 60 'All set|login screen'; then pass "says the account is made"; else fail "says the account is made"; fi

# Press OK on "All set!". The login screen is recognised by its own buttons
# (the "All set!" box itself says "Log in as ..."), and OK is pressed again
# if the first press came before the box could take it.
at_login=false
for _ in 1 2 3; do
    sleep 3
    press_enter
    if wait_for login 60 'Shut ?Down|Virtual Keyboard|Restart'; then
        at_login=true
        break
    fi
done
if $at_login; then
    pass "Ollie OS goes to the login screen, showing $USERNAME"
    if read_screen login-recovery | grep -qiE 'Recovery ?Mode'; then pass "the login screen has the Recovery Mode button"; else fail "the login screen has the Recovery Mode button"; fi
else
    fail "Ollie OS goes to the login screen, showing $USERNAME"
fi

sleep 5
type_text "$PASSWORD"
sleep 1
press_enter
# The desktop: the bar's search box or the wallpaper's name, and no
# password box any more.
if wait_for desktop 180 '(Search|Google|Ollie ?OS)' && ! read_screen desktop-check | grep -qiE 'Password'; then
    pass "logging in with the new password opens the desktop"
else
    fail "logging in with the new password opens the desktop"
fi
# The setup account's desktop has the Install Ollie OS icon; the new
# account's does not, which shows this desktop is really $USERNAME's.
if read_screen whose-desktop | grep -qiE 'Install Ollie'; then
    fail "the desktop belongs to $USERNAME, not the setup account"
else
    pass "the desktop belongs to $USERNAME, not the setup account"
fi
# The Welcome window must not come back for the new account.
sleep 20
if read_screen after | grep -qiE 'Welcome to Ollie|Create your username'; then
    fail "the Welcome window does not ask again"
else
    pass "the Welcome window does not ask again"
fi
# The start menu (Ollie OS's own copy of KDE's): Recovery Mode in its bottom
# row, next to Shut Down.
in_menu=false
for _ in 1 2 3; do
    press_meta
    if wait_for start-menu 30 'Shut ?Down|Restart|Sleep'; then
        in_menu=true
        break
    fi
done
if $in_menu && read_screen start-menu-recovery | grep -qiE 'Recovery ?Mode'; then
    pass "the start menu has Recovery Mode next to Shut Down"
else
    fail "the start menu has Recovery Mode next to Shut Down"
fi
press_escape
sleep 3
# A picture of the desktop for Ollie OS's web page (not a check): the
# first-start questions and the Tour answered with Escape ("not now"),
# then the desktop as it is, with Welcome on it.
for _ in 1 2 3 4 5 6; do
    press_escape
    sleep 5
done
sleep 10
screenshot "$out/step-999-picture.png" || true

stop_vm
trap - EXIT
{
    echo "== First start, in $mode"
    printf '%s\n' "${results[@]}"
    if [[ -f "$out/serial.log" ]]; then
        echo
        echo "== Ollie OS services"
        sed 's/\x1b\[[0-9;]*m//g' "$out/serial.log" | grep -aE 'ollie-|Display Manager|Session [0-9]+ of User' | sort -u | head -n 40 || true
        echo
        echo "== Graphics and login screen problems"
        sed 's/\x1b\[[0-9;]*m//g' "$out/serial.log" | tr -d '\r' |
            grep -aiE 'sddm|kwin|drm|qxl|virtio.?gpu|wayland|failed|error|segfault|core dump' |
            grep -viE 'audit:|ACPI' | head -n 120 || true
    fi
    if [[ -f "$out/VBox.log" ]]; then
        echo
        echo "== VirtualBox: problems in VBox.log"
        grep -aiE 'error|fail|guru|VERR_' "$out/VBox.log" | grep -viE 'VERR_NOT_SUPPORTED|VERR_FILE_NOT_FOUND|fUnrestricted' | head -n 40 || true
    fi
} >"$out/summary.txt"
cat "$out/summary.txt"
! printf '%s\n' "${results[@]}" | grep -q '^FAIL'
