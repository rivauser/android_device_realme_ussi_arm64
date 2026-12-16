# Android device tree for realme ussi_arm64_full (ussi_arm64)

```
#
# Copyright (C) 2026 The Android Open Source Project
# Copyright (C) 2026 SebaUbuntu's TWRP device tree generator
#
# SPDX-License-Identifier: Apache-2.0
#
```

## Replace the recovery ramdisk from TWRP

`vendor_boot` contains the recovery ramdisk as a fragment; there is no separate
ramdisk partition to flash. Build releases include `ramdisk-recovery.img`, which
can replace that fragment while preserving the other `vendor_boot` fragments,
DTB, and bootconfig.

In TWRP, copy the matching build's `ramdisk-recovery.img` to accessible storage,
then run this from the TWRP terminal or ADB shell (choose a new backup filename):

```sh
patch_vendor_boot --flash /external_sd/ramdisk-recovery.img /external_sd/vendor_boot_backup.img
```

The script backs up and verifies the active slot's `vendor_boot` before flashing.
It leaves both the backup and patched image at the supplied path and its
`.patched` suffix. It only flashes when the active `vbmeta` has AVB flags `3`
(verification and hashtree disabled), because the repacked image has no valid
AVB footer. Keep the backup until the device has rebooted successfully.
