#
# Copyright (C) 2026 The Android Open Source Project
# Copyright (C) 2026 SebaUbuntu's TWRP device tree generator
#
# SPDX-License-Identifier: Apache-2.0
#

$(call inherit-product, $(SRC_TARGET_DIR)/product/core_64_bit.mk)
$(call inherit-product, vendor/twrp/config/common.mk)
$(call inherit-product, device/realme/ussi_arm64/device.mk)

PRODUCT_DEVICE := ussi_arm64
PRODUCT_NAME := twrp_ussi_arm64
PRODUCT_BRAND := realme
PRODUCT_MODEL := RMX3830
PRODUCT_MANUFACTURER := realme

PRODUCT_BUILD_PROP_OVERRIDES += \
    PRIVATE_BUILD_DESC="ussi_arm64_full-user 15 AP3A.240905.015.A2 159 release-keys"

BUILD_FINGERPRINT := realme/RMX3830/RE58BC:15/AP3A.240905.015.A2/T.R4T2.1749182888:user/release-keys

PRODUCT_COPY_FILES += \
    $(LOCAL_PATH)/prebuilt/vendor_boot_stock.img:$(TARGET_COPY_OUT_RECOVERY)/root/system/etc/twrp.d/vendor_boot_stock.img   
