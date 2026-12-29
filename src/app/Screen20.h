#pragma once
#include <stdint.h>
#include <string.h>

// One bit per pixel. The LCD retains the last complete frame during upload.
namespace Screen20 {
struct Frame {
    uint8_t bits[2304];
    // LCD21: 24 horizontal 80x8 tiles, each 80 mask bytes + 16 ink indices.
    uint32_t dirty;
    bool color, valid;
    static constexpr uint32_t all = 0xffffff;
    static uint16_t ink(uint8_t n) {
        static const uint16_t palette[] = {0xffff, 0x577a, 0x46df, 0x5cdf, 0x951f, 0xcc9f, 0xfc1a, 0xfb2e,
                                           0xfc89, 0xfeca, 0xb7aa, 0x5771, 0xc6bd, 0x9558, 0xe5b1, 0x87fd};
        return palette[n & 15];
    }
    int32_t sequence;
    uint8_t next;
    bool ready, visible;
    uint32_t last;
    void reset() {
        next = 0;
        ready = visible = valid = color = false;
        dirty = 0;
    }
    bool part(int32_t id, int index, const char* data, bool rgb = false) {
        if (ready || index < 0 || index >= (rgb ? 24 : 20) || id <= 0)
            return false;
        if (rgb) {
            if (!color || id != sequence) {
                if (dirty)
                    valid = false;
                dirty = 0;
                sequence = id;
            }
            color = true;
            next = 0;
        } else if (!index) {
            next = 0;
            sequence = id;
            color = false;
            valid = false;
            dirty = 0;
        }
        if ((!rgb && (color || next != index)) || sequence != id || strlen(data) != 128)
            return false;
        if (rgb)
            dirty |= 1u << index;
        const char* alphabet = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/";
        uint32_t v = 0;
        uint8_t* out = bits + index * 96;
        for (int i = 0; i < 128; i++) {
            const char* p = strchr(alphabet, data[i]);
            if (!p)
                return false;
            v = (v << 6) | uint32_t(p - alphabet);
            if ((i & 3) == 3) {
                *out++ = v >> 16;
                *out++ = v >> 8;
                *out++ = v;
            }
        }
        if (!rgb)
            next++;
        return true;
    }
    bool commit(int32_t id, int32_t expected, uint32_t now, bool rgb = false) {
        if (ready || id <= 0 || color != rgb)
            return false;
        if (rgb) {
            if ((dirty && sequence != id) || (!valid && dirty != all))
                return false;
            sequence = id;
        } else if (next != 20 || sequence != id)
            return false;
        next = 0;
        uint32_t crc = 0xffffffffu;
        for (int i = 0; i < (rgb ? 2304 : 1920); i++) {
            uint8_t b = bits[i];
            crc ^= b;
            for (int j = 0; j < 8; j++)
                crc = (crc >> 1) ^ ((crc & 1) ? 0xedb88320u : 0);
        }
        if (int32_t((~crc) & 0x7fffffffu) != expected)
            return false;
        if (rgb && !visible)
            dirty = all;
        valid = rgb;
        ready = true;
        last = now;
        return true;
    }
};
} // namespace Screen20
