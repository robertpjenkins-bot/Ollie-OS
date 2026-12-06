#!/bin/bash
RT="$(cd "$(dirname "$0")" && pwd)"
M=$RT/m
for d in "$M/new" "$M/top2" "$M/root" "$RT/isom" "$M/top"; do
    mountpoint -q "$d" && umount -R -l "$d"
done
if [[ -f $RT/loops ]]; then
    for l in $(cat "$RT/loops"); do losetup -d "$l" 2>/dev/null; done
    rm -f "$RT/loops"
fi
rm -f "$RT/disk.img" "$RT/boot.img"
