#pragma once
#include "Sine13.h"
#include <math.h>
namespace DSP13 {
struct Frame {
    int32_t re[1024], im[1024];
    uint32_t power[512];
    uint8_t peaks[256], prev[256], cap[256];
    int best;
    float bin, db;
    void transform(const uint16_t* src) {
        int sum = 0;
        for (int i = 0; i < 1024; i++)
            sum += src[i];
        int mean = (sum + 512) >> 10;
        // Periodic Hann, bit reversed input. ADC codes are expanded to 12 bits.
        for (int i = 0, j = 0; i < 1024; i++) {
            int w = 32767 - sine13[(i + 256) & 1023];
            re[j] = ((int(src[i]) - mean) * w + 32768) >> 16;
            im[j] = 0;
            int bit = 512;
            while (bit && (j & bit)) {
                j ^= bit;
                bit >>= 1;
            }
            j |= bit;
        }
        for (int h = 1; h < 1024; h *= 2) {
            for (int j = 0; j < h; j++) {
                int k = j * (512 / h);
                int32_t c = sine13[k + 256], s = sine13[k];
                for (int a = j; a < 1024; a += 2 * h) {
                    int b = a + h;
                    int32_t u = (int64_t(c) * re[b] + int64_t(s) * im[b] + 16384) >> 15;
                    int32_t v = (int64_t(c) * im[b] - int64_t(s) * re[b] + 16384) >> 15;
                    re[b] = re[a] - u;
                    im[b] = im[a] - v;
                    re[a] += u;
                    im[a] += v;
                }
            }
        }
        power[0] = 0;
        best = 1;
        for (int i = 1; i < 512; i++) {
            int32_t a = re[i] >> 5, b = im[i] >> 5;
            power[i] = uint32_t(a * a) + uint32_t(b * b);
            if (power[i] > power[best])
                best = i;
        }
        bin = best;
        float p = power[best];
        db = p ? 10 * log10f(p / 268435456.f) : -100;
        if (best > 1 && best < 511 && p > 0) {
            float a = sqrtf(power[best - 1]), b = sqrtf(p), c = sqrtf(power[best + 1]);
            float offset = 2 * (c - a) / (a + 2 * b + c);
            bin += offset;
            // Correct Hann scalloping for isolated tones.
            float q = offset * offset;
            db += q * (5.602f + 0.36f * q);
        }
    }
    // Approximate 2 pixels/dB via normalized binary mantissa.
    static int height(uint32_t p) {
        if (!p)
            return 0;
        int n = 31 - __builtin_clz(p);
        int y = 144 + (n - 28) * 6 + int(((p << (31 - n)) >> 24) - 128) * 6 / 128;
        return y < 0 ? 0 : y > 144 ? 144 : y;
    }
};
struct Wave {
    int shape = 0, hz = 1000, span = 2000, center = 1550, duty = 50;
    uint16_t data[100];
    void make() {
        unsigned seed = 321;
        for (int i = 0; i < 100; i++) {
            int y;
            switch (shape) {
            case 1:
                y = i < duty ? 32767 : -32767;
                break;
            case 2:
                y = 32767 - abs(i - 50) * 65534 / 50;
                break;
            case 3:
                y = i * 65534 / 99 - 32767;
                break;
            case 4:
                y = 32767 - i * 65534 / 99;
                break;
            case 5:
                seed = 1664525u * seed + 1013904223u;
                y = int(seed >> 16) - 32768;
                break;
            default:
                y = sine13[(i * 1024 + 50) / 100];
                break;
            }
            int mv = center + span * y / 65534;
            data[i] = (mv * 4095 + 1650) / 3300;
        }
    }
};
} // namespace DSP13
