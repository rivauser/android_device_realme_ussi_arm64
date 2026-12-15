#
# Copyright (C) 2026 The Android Open Source Project
# Copyright (C) 2026 SebaUbuntu's TWRP device tree generator
#
# SPDX-License-Identifier: Apache-2.0
#
# Realme C51 (RMX3830) - Unisoc T612 (ums9230) - TWRP
# Recovery lives in vendor_boot (header v4), A/B + dynamic partitions

DEVICE_PATH := device/realme/ussi_arm64

# For building with minimal manifest
ALLOW_MISSING_DEPENDENCIES := true

# A/B
AB_OTA_UPDATER := true
AB_OTA_PARTITIONS += \
    vbmeta_vendor \
    vbmeta \
    vbmeta_system \
    vendor \
    system_dlkm \
    boot \
    vendor_boot \
    dtbo \
    product \
    system_ext \
    vendor_dlkm \
    odm \
    system

# Architecture
TARGET_ARCH := arm64
TARGET_ARCH_VARIANT := armv8-a
TARGET_CPU_ABI := arm64-v8a
TARGET_CPU_ABI2 :=
TARGET_CPU_VARIANT := generic
TARGET_CPU_VARIANT_RUNTIME := cortex-a75

TARGET_2ND_ARCH := arm
TARGET_2ND_ARCH_VARIANT := armv7-a-neon
TARGET_2ND_CPU_ABI := armeabi-v7a
TARGET_2ND_CPU_ABI2 := armeabi
TARGET_2ND_CPU_VARIANT := generic
TARGET_2ND_CPU_VARIANT_RUNTIME := cortex-a55

# APEX
DEXPREOPT_GENERATE_APEX_IMAGE := true

# Bootloader
TARGET_BOOTLOADER_BOARD_NAME := ums9230_hulk
TARGET_NO_BOOTLOADER := true

# Display
TARGET_SCREEN_DENSITY := 320

# Platform
TARGET_BOARD_PLATFORM := ums9230

# Kernel
BOARD_BOOTIMG_HEADER_VERSION := 4
BOARD_KERNEL_BASE := 0x00000000
BOARD_KERNEL_CMDLINE := console=ttyS1,115200n8 bootconfig
BOARD_KERNEL_PAGESIZE := 4096
BOARD_RAMDISK_OFFSET := 0x05400000
BOARD_KERNEL_TAGS_OFFSET := 0x00000100
BOARD_KERNEL_IMAGE_NAME := Image
BOARD_RAMDISK_USE_LZ4 := true

BOARD_MKBOOTIMG_ARGS += --header_version $(BOARD_BOOTIMG_HEADER_VERSION)
BOARD_MKBOOTIMG_ARGS += --ramdisk_offset $(BOARD_RAMDISK_OFFSET)
BOARD_MKBOOTIMG_ARGS += --tags_offset $(BOARD_KERNEL_TAGS_OFFSET)

TARGET_KERNEL_CONFIG := ussi_arm64_defconfig
TARGET_KERNEL_SOURCE := kernel/realme/ussi_arm64

# Kernel - prebuilt
TARGET_FORCE_PREBUILT_KERNEL := true
ifeq ($(TARGET_FORCE_PREBUILT_KERNEL),true)
TARGET_PREBUILT_KERNEL := $(DEVICE_PATH)/prebuilt/kernel
TARGET_PREBUILT_DTB := $(DEVICE_PATH)/prebuilt/dtb.img
BOARD_MKBOOTIMG_ARGS += --dtb $(TARGET_PREBUILT_DTB)
BOARD_INCLUDE_DTB_IN_BOOTIMG :=
endif

# Recovery in vendor_boot (NOT recovery-as-boot)
BOARD_BOOT_HEADER_VERSION := 4
BOARD_INCLUDE_RECOVERY_RAMDISK_IN_VENDOR_BOOT := true
BOARD_MOVE_RECOVERY_RESOURCES_TO_VENDOR_BOOT := true
BOARD_VENDOR_BOOTIMAGE_PARTITION_SIZE := 0x06400000

# Partitions
BOARD_FLASH_BLOCK_SIZE := 262144
BOARD_BOOTIMAGE_PARTITION_SIZE := 104857600
BOARD_HAS_LARGE_FILESYSTEM := true

# File systems
BOARD_SYSTEMIMAGE_PARTITION_TYPE := ext4
BOARD_USERDATAIMAGE_FILE_SYSTEM_TYPE := f2fs
BOARD_VENDORIMAGE_FILE_SYSTEM_TYPE := ext4
TARGET_COPY_OUT_VENDOR := vendor
TARGET_USERIMAGES_USE_EXT4 := true
TARGET_USERIMAGES_USE_F2FS := true
TARGET_USES_MKE2FS := true

# Dynamic partitions
BOARD_SUPER_PARTITION_SIZE := 9126805504
BOARD_SUPER_PARTITION_GROUPS := realme_dynamic_partitions
BOARD_REALME_DYNAMIC_PARTITIONS_PARTITION_LIST := system system_ext vendor odm product vendor_dlkm
BOARD_REALME_DYNAMIC_PARTITIONS_SIZE := 9122611200
BOARD_USES_METADATA_PARTITION := true

# Recovery
TARGET_RECOVERY_PIXEL_FORMAT := RGBX_8888
TARGET_RECOVERY_FSTAB := $(DEVICE_PATH)/recovery.fstab
BOARD_SUPPRESS_SECURE_ERASE := true

# Verified Boot
BOARD_AVB_ENABLE := true
BOARD_AVB_MAKE_VBMETA_IMAGE_ARGS += --flags 3

# Hack: prevent anti rollback
PLATFORM_SECURITY_PATCH := 2099-12-31
VENDOR_SECURITY_PATCH := 2099-12-31
PLATFORM_VERSION := 16.1.0

# Encryption (FBE + metadata)
TW_INCLUDE_CRYPTO := true
TW_INCLUDE_CRYPTO_FBE := true
TW_INCLUDE_FBE_METADATA_DECRYPT := true

# Load stock vendor modules (touch, display, storage, USB) in recovery
TW_LOAD_VENDOR_MODULES := "printk_cpuid.ko native_hang_monitor.ko timer-sprd.ko trusty.ko trusty-pm.ko trusty-log.ko trusty-irq.ko trusty-ipc.ko trusty-virtio.ko sprd_shm.ko regmap-hook.ko sprd_wdt_fiq.ko sprd_sip_svc.ko sprd_systimer.ko sprd_time_sync.ko sprd_time_sync_cp.ko clk-sprd.ko ums9230-clk.ko sysdump.ko iolimit.ko unisoc-sched.ko spi-sprd-adi.ko sprd-pmic-spi.ko rtc-sc27xx.ko sc2730-regulator.ko sprd_soc_id.ko sprd_hwspinlock.ko nvmem-sc27xx-efuse.ko nvmem_sprd_cache_efuse.ko nvmem_sprd_efuse.ko rpmb.ko ufs_sprd.ko i2c-sprd.ko i2c-sprd-hw-v2.ko sprd_7sreset.ko trusty-tui.ko sprd_thermal.ko sprd_soc_thm.ko sprd_thermal_ctl.ko sprd-cpufreq-v2.ko gpio-eic-sprd.ko gpio-sprd.ko gpio-pmic-eic-sprd.ko sdhci-sprd.ko mmc_hsq.ko mmc_swcq.ko shutdown_detect.ko sprd_pmic_syscon.ko oplus_phoenix.ko sensorhub.ko sprd_power_manager.ko sprd_pdbg.ko unisoc-mailbox.ko sprd-sipc-virt-bus.ko sipc-core.ko spipe.ko spool.ko sipx.ko sprd_pmic_refout.ko nfc_i2c.ko seth.ko sprd_modem_loader.ko sprd_cp_dump.ko sprd_iq.ko slog_bridge.ko sbuf_bridge.ko sblock_bridge.ko usb_f_vser.ko sprd_u_serial.ko sprd_usb_f_serial.ko sprd_u_ether.ko sprd_usb_f_rndis.ko novatek_nt36528_spi_ts.ko focaltech_ft8756_spi_ts.ko lcd_bias_adjust.ko focaltech_ft8725_spi_ts.ko nvt_nt36xxx_spi_ts.ko sprd_cache_print.ko sprd_trng.ko sprd-bc1p2.ko sprd_usbpinmux.ko sprd_flash_drv.ko flash_ic_ocp8137.ko flash_ic_ocp81375.ko sprd_camsys_pw_domain.ko unisoc_mm_emem.ko sprd-dma.ko system_heap.ko unisoc-iommu.ko ion_ipc_trusty.ko cma_heap.ko sprd-dmabuf.ko sprd_sensor.ko sprd_camera.ko sprd_cpp.ko apsys-dvfs.ko sprd-drm.ko sprd-gsp.ko extcon-usb-gpio.ko microarray_fp.ko core.ko gpio.ko pinctrl.ko sprd-vsp-pw-domain.ko vpu.ko jpg.ko leds-sc27xx-bltc.ko ledtrig-pattern.ko pinctrl-sprd.ko pinctrl-sprd-qogirl6.ko spi-sprd.ko pwm-sprd.ko flash_ic_sgm3785.ko sc27xx_adc.ko sc27xx-poweroff.ko oplus_chg.ko sprd-proc-bootdevice.ko device_info.ko hardware_info.ko sc27xx-vibra.ko sprd_tcpm.ko phy-sprd-commonphy.ko phy-sprd-qogirl6.ko sc27xx_typec.ko sc27xx_fuel_gauge.ko sprd_uid.ko sy65153_wireless_charger.ko sprd_typec_displayport.ko sc27xx_pd.ko omnivision_tcm-modules.ko focaltech_touch-modules.ko himax_mmi-modules.ko jadard_touch-modules.ko chipone-tddi-modules.ko jiiov_fp.ko silead_fp.ko musb_hdrc.ko musb_sprd.ko agdsp_pd.ko audio-dsp-dump.ko audio_mem.ko sprd_apipe.ko audio_sipc.ko audio-pipe.ko mcdt_hw_r2p0.ko sprd_audcp_dvfs.ko sprd_audcp_boot.ko snd-soc-sipa.ko snd-soc-sipa-tuning.ko snd-soc-sprd-codec-sc2730.ko snd-soc-sprd-codec-sc2730-power.ko snd-soc-sprd-codec-sc2730-power-dev.ko snd-soc-sprd-dummy-codec.ko snd-soc-sprd-pdm-r2p0.ko snd-soc-sprd-pa-ucp1301.ko sprd-platform-pcm-routing.ko snd-soc-sprd-vbc-v4.ko snd-soc-sprd-vbc-fe.ko sprd-dmaengine-pcm.ko sprd-compr-2stage-dma.ko snd-soc-sprd-card.ko unisoc_mm_reclaim.ko hung_task_enhance.ko zram.ko zsmalloc.ko ntfs3.ko"

# TWRP configuration
TW_THEME := portrait_hdpi
TW_EXTRA_LANGUAGES := true
TW_SCREEN_BLANK_ON_BOOT := true
TW_INPUT_BLACKLIST := "hbtp_vm"
TW_USE_TOOLBOX := true
TW_INCLUDE_REPACKTOOLS := true
TW_INCLUDE_RESETPROP := true
TW_INCLUDE_LIBRESETPROP := true
TW_HAS_NO_RECOVERY_PARTITION := true
TW_NO_SCREEN_TIMEOUT := false

# Brightness
TW_BRIGHTNESS_PATH := "/sys/class/backlight/sprd_backlight/brightness"
TW_MAX_BRIGHTNESS := 1023
TW_DEFAULT_BRIGHTNESS := 600

# Vibration (AIDL haptics)
TW_SUPPORT_INPUT_AIDL_HAPTICS := true

# Debug build helpers (remove for release)
TARGET_RECOVERY_DEVICE_MODULES += debuggerd
RECOVERY_BINARY_SOURCE_FILES += $(TARGET_OUT_EXECUTABLES)/debuggerd
