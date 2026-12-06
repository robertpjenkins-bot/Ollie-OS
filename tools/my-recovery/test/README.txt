A real test of My Recovery (needs root, btrfs and loop devices):
  bash run-test.sh OLLIE-OS.iso TOOLDIR SET-ACCOUNT   (TOOLDIR: my-recovery and recovery-helper)
  bash verify.sh SET-ACCOUNT                          (29 checks, then makes the account "alex")
  bash cleanup.sh
It makes a pretend installed Ollie OS (btrfs @ and @home, /boot with the
start-up menu entry) from the ISO, a person "kid" with files, settings, a game
save, a Steam game and Firefox logins, runs My Recovery as kid (answering YES),
then checks what was kept and that the first account gets it. Where the test
machine's kernel cannot open ISO files, a stand-in shows the ISO's unpacked
/arch instead (run-test.sh says where); everything else is real. Its /boot is
ext4 (FAT may be missing there too); Recovery Mode does not mind which.
