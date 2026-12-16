/*
 * Replace the recovery ramdisk fragment in an Android vendor_boot v4 image.
 *
 * SPDX-License-Identifier: Apache-2.0
 */

#include <errno.h>
#include <fcntl.h>
#include <inttypes.h>
#include <linux/fs.h>
#include <stdbool.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/ioctl.h>
#include <sys/stat.h>
#include <sys/types.h>
#include <unistd.h>

#define PAGE_SIZE 4096U
#define VENDOR_BOOT_HEADER_V4_SIZE 2128U
#define RAMDISK_TABLE_ENTRY_SIZE 108U
#define RECOVERY_RAMDISK_TYPE 2U

struct file_data {
    uint8_t *data;
    size_t size;
};

static uint32_t read_u32(const uint8_t *data) {
    return (uint32_t)data[0] |
           (uint32_t)data[1] << 8 |
           (uint32_t)data[2] << 16 |
           (uint32_t)data[3] << 24;
}

static void write_u32(uint8_t *data, uint32_t value) {
    data[0] = (uint8_t)value;
    data[1] = (uint8_t)(value >> 8);
    data[2] = (uint8_t)(value >> 16);
    data[3] = (uint8_t)(value >> 24);
}

static bool align_page(size_t value, size_t *aligned) {
    if (value > SIZE_MAX - (PAGE_SIZE - 1)) {
        return false;
    }
    *aligned = (value + PAGE_SIZE - 1) & ~(PAGE_SIZE - 1);
    return true;
}

static bool read_file(const char *path, struct file_data *file) {
    struct stat st;
    uint64_t size;
    int fd = open(path, O_RDONLY | O_CLOEXEC);
    if (fd < 0) {
        fprintf(stderr, "cannot open %s: %s\n", path, strerror(errno));
        return false;
    }
    if (fstat(fd, &st) != 0) {
        fprintf(stderr, "cannot stat %s: %s\n", path, strerror(errno));
        close(fd);
        return false;
    }
    if (S_ISREG(st.st_mode)) {
        if (st.st_size <= 0) {
            fprintf(stderr, "%s is empty\n", path);
            close(fd);
            return false;
        }
        size = (uint64_t)st.st_size;
    } else if (S_ISBLK(st.st_mode)) {
        if (ioctl(fd, BLKGETSIZE64, &size) != 0) {
            fprintf(stderr, "cannot get block-device size for %s: %s\n",
                    path, strerror(errno));
            close(fd);
            return false;
        }
    } else {
        fprintf(stderr, "%s is not a regular file or block device\n", path);
        close(fd);
        return false;
    }
    if (size > SIZE_MAX) {
        fprintf(stderr, "%s is too large for this device\n", path);
        close(fd);
        return false;
    }

    file->data = malloc((size_t)size);
    file->size = (size_t)size;
    if (file->data == NULL) {
        fprintf(stderr, "not enough memory to read %s\n", path);
        close(fd);
        return false;
    }

    size_t done = 0;
    while (done < file->size) {
        ssize_t count = read(fd, file->data + done, file->size - done);
        if (count < 0 && errno == EINTR) {
            continue;
        }
        if (count <= 0) {
            fprintf(stderr, "short read from %s\n", path);
            free(file->data);
            file->data = NULL;
            file->size = 0;
            close(fd);
            return false;
        }
        done += (size_t)count;
    }
    close(fd);
    return true;
}

static bool write_file(const char *path, const uint8_t *data, size_t size) {
    int fd = open(path, O_WRONLY | O_CREAT | O_TRUNC | O_CLOEXEC, 0600);
    if (fd < 0) {
        fprintf(stderr, "cannot create %s: %s\n", path, strerror(errno));
        return false;
    }
    size_t done = 0;
    while (done < size) {
        ssize_t count = write(fd, data + done, size - done);
        if (count < 0 && errno == EINTR) {
            continue;
        }
        if (count <= 0) {
            fprintf(stderr, "short write to %s\n", path);
            close(fd);
            return false;
        }
        done += (size_t)count;
    }
    if (fsync(fd) != 0) {
        fprintf(stderr, "cannot sync %s: %s\n", path, strerror(errno));
        close(fd);
        return false;
    }
    return close(fd) == 0;
}

static bool replace_recovery_ramdisk(const struct file_data *image,
                                     const struct file_data *ramdisk,
                                     uint8_t **output) {
    size_t header_size;
    size_t dtb_size;
    size_t table_size;
    size_t table_count;
    size_t entry_size;
    size_t bootconfig_size;
    size_t old_ramdisk_size;
    size_t old_ramdisk_start;
    size_t dtb_start;
    size_t table_start;
    size_t bootconfig_start;
    size_t new_ramdisk_size = 0;
    size_t new_table_start;
    size_t new_bootconfig_start;
    size_t recovery_entries = 0;

    if (image->size < VENDOR_BOOT_HEADER_V4_SIZE ||
        memcmp(image->data, "VNDRBOOT", 8) != 0) {
        fprintf(stderr, "input is not a vendor_boot image\n");
        return false;
    }
    if (read_u32(image->data + 8) != 4 ||
        read_u32(image->data + 12) != PAGE_SIZE) {
        fprintf(stderr, "only vendor_boot header version 4 is supported\n");
        return false;
    }

    old_ramdisk_size = read_u32(image->data + 24);
    header_size = read_u32(image->data + 2096);
    dtb_size = read_u32(image->data + 2100);
    table_size = read_u32(image->data + 2112);
    table_count = read_u32(image->data + 2116);
    entry_size = read_u32(image->data + 2120);
    bootconfig_size = read_u32(image->data + 2124);

    if (header_size < VENDOR_BOOT_HEADER_V4_SIZE ||
        entry_size != RAMDISK_TABLE_ENTRY_SIZE ||
        table_count == 0 ||
        table_count > SIZE_MAX / entry_size ||
        table_size != table_count * entry_size) {
        fprintf(stderr, "invalid vendor_boot v4 header or ramdisk table\n");
        return false;
    }
    if (!align_page(header_size, &old_ramdisk_start) ||
        old_ramdisk_start > image->size ||
        old_ramdisk_size > image->size - old_ramdisk_start ||
        !align_page(old_ramdisk_start + old_ramdisk_size, &dtb_start) ||
        dtb_start > image->size ||
        dtb_size > image->size - dtb_start ||
        !align_page(dtb_start + dtb_size, &table_start) ||
        table_start > image->size ||
        table_size > image->size - table_start ||
        !align_page(table_start + table_size, &bootconfig_start) ||
        bootconfig_start > image->size ||
        bootconfig_size > image->size - bootconfig_start) {
        fprintf(stderr, "vendor_boot image sections exceed image bounds\n");
        return false;
    }

    for (size_t i = 0; i < table_count; ++i) {
        const uint8_t *entry = image->data + table_start + i * entry_size;
        size_t fragment_size = read_u32(entry);
        size_t fragment_offset = read_u32(entry + 4);
        size_t fragment_type = read_u32(entry + 8);
        if (fragment_offset > old_ramdisk_size ||
            fragment_size > old_ramdisk_size - fragment_offset) {
            fprintf(stderr, "ramdisk table entry exceeds ramdisk bounds\n");
            return false;
        }
        if (fragment_type == RECOVERY_RAMDISK_TYPE) {
            ++recovery_entries;
            fragment_size = ramdisk->size;
        }
        if (fragment_size > UINT32_MAX ||
            new_ramdisk_size > UINT32_MAX - fragment_size) {
            fprintf(stderr, "updated ramdisk is too large\n");
            return false;
        }
        new_ramdisk_size += fragment_size;
    }
    if (recovery_entries != 1) {
        fprintf(stderr, "expected exactly one recovery ramdisk fragment, found %zu\n",
                recovery_entries);
        return false;
    }
    if (table_size > image->size) {
        fprintf(stderr, "ramdisk table is too large\n");
        return false;
    }

    size_t new_dtb_start;
    if (!align_page(old_ramdisk_start + new_ramdisk_size, &new_dtb_start) ||
        new_dtb_start > image->size ||
        dtb_size > image->size - new_dtb_start ||
        !align_page(new_dtb_start + dtb_size, &new_table_start) ||
        new_table_start > image->size ||
        table_size > image->size - new_table_start ||
        !align_page(new_table_start + table_size, &new_bootconfig_start) ||
        new_bootconfig_start > image->size ||
        bootconfig_size > image->size - new_bootconfig_start ||
        new_bootconfig_start + bootconfig_size > image->size - PAGE_SIZE) {
        fprintf(stderr, "updated image does not fit the vendor_boot partition\n");
        return false;
    }

    uint8_t *result = calloc(1, image->size);
    if (result == NULL) {
        fprintf(stderr, "not enough memory to build vendor_boot image\n");
        return false;
    }
    memcpy(result, image->data, header_size);
    write_u32(result + 24, (uint32_t)new_ramdisk_size);
    write_u32(result + 2112, (uint32_t)table_size);

    size_t output_offset = 0;
    for (size_t i = 0; i < table_count; ++i) {
        const uint8_t *entry = image->data + table_start + i * entry_size;
        size_t fragment_size = read_u32(entry);
        size_t fragment_offset = read_u32(entry + 4);
        size_t fragment_type = read_u32(entry + 8);
        const uint8_t *fragment = image->data + old_ramdisk_start + fragment_offset;
        if (fragment_type == RECOVERY_RAMDISK_TYPE) {
            fragment = ramdisk->data;
            fragment_size = ramdisk->size;
        }
        memcpy(result + old_ramdisk_start + output_offset, fragment, fragment_size);
        output_offset += fragment_size;
    }

    memcpy(result + new_dtb_start, image->data + dtb_start, dtb_size);
    memcpy(result + new_table_start, image->data + table_start, table_size);
    output_offset = 0;
    for (size_t i = 0; i < table_count; ++i) {
        uint8_t *entry = result + new_table_start + i * entry_size;
        size_t fragment_size = read_u32(entry);
        if (read_u32(entry + 8) == RECOVERY_RAMDISK_TYPE) {
            fragment_size = ramdisk->size;
        }
        if (fragment_size > new_ramdisk_size - output_offset) {
            free(result);
            fprintf(stderr, "invalid updated ramdisk table\n");
            return false;
        }
        write_u32(entry, (uint32_t)fragment_size);
        write_u32(entry + 4, (uint32_t)output_offset);
        output_offset += fragment_size;
    }
    memcpy(result + new_bootconfig_start,
           image->data + bootconfig_start, bootconfig_size);

    *output = result;
    return true;
}

int main(int argc, char **argv) {
    if (argc != 4) {
        fprintf(stderr,
                "Usage: %s <vendor_boot-device-or-image> <recovery-ramdisk.img> <output.img>\n",
                argv[0]);
        return 2;
    }

    struct file_data image = {0};
    struct file_data ramdisk = {0};
    uint8_t *output = NULL;
    int status = 1;

    if (!read_file(argv[1], &image) || !read_file(argv[2], &ramdisk)) {
        goto done;
    }
    if (!replace_recovery_ramdisk(&image, &ramdisk, &output)) {
        goto done;
    }
    if (!write_file(argv[3], output, image.size)) {
        goto done;
    }
    fprintf(stderr, "Created patched vendor_boot image (%zu bytes)\n", image.size);
    status = 0;

done:
    free(output);
    free(ramdisk.data);
    free(image.data);
    return status;
}
