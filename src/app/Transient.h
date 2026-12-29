#pragma once
#include <stdint.h>
#include <math.h>
namespace Transient {
static const unsigned rates[] = {625, 125, 25, 5};
static const int resistors[] = {2200, 4700, 10000, 22000, 47000};
enum Quality { GOOD, LOW_SIGNAL, FAST, SLOW, SHAPE, UNSTABLE };
struct Fit {
    float us, rise, fall;
    int edge, lo, hi;
};
inline int cell(const uint16_t* p, int i) {
    return p[i & 511];
}
inline float edgeTime(const uint16_t* p, int mid, int level, int sign) {
    for (int i = mid - 90; i < mid + 100; i++) {
        int a = sign * (cell(p, i) - level), b = sign * (cell(p, i + 1) - level);
        if (a <= 0 && b > 0)
            return float(i - mid) - float(a) / (b - a);
    }
    return 999;
}
inline Quality fit(const uint16_t* p, unsigned fs, Fit& v) {
    int low = 4096, high = 0;
    for (int i = 0; i < 512; i++) {
        int a = p[i];
        if (a < low)
            low = a;
        if (a > high)
            high = a;
    }
    if (high - low < 600)
        return LOW_SIGNAL;
    int up = -1, down = -1, half = (low + high) / 2;
    for (int i = 0; i < 512; i++) {
        if (cell(p, i - 2) < half && cell(p, i + 2) > half && up < 0)
            up = i;
        if (cell(p, i - 2) > half && cell(p, i + 2) < half && down < 0)
            down = i;
    }
    if (up < 0 || down < 0 || abs(((down - up + 512) % 512) - 256) > 16)
        return SHAPE;
    int a = 0, b = 0;
    for (int i = 16; i < 56; i++) {
        a += cell(p, up - i);
        b += cell(p, down - i);
    }
    low = a / 40;
    high = b / 40;
    if (high - low < 600)
        return LOW_SIGNAL;
    float width[2];
    for (int j = 0; j < 2; j++) {
        int base = j ? high : low, span = j ? low - high : high - low, mid = j ? down : up, sgn = j ? -1 : 1;
        float t1 = edgeTime(p, mid, base + span / 5, sgn);
        float t2 = edgeTime(p, mid, base + span / 2, sgn);
        float t3 = edgeTime(p, mid, base + span * 4 / 5, sgn);
        if (t1 > 200 || t2 > 200 || t3 > 200)
            return SLOW;
        float w = t3 - t1;
        if (w < 6)
            return FAST;
        if (w > 46)
            return SLOW;
        float shape = (t2 - t1) / w;
        if (shape < 0.24f || shape > 0.435f)
            return SHAPE;
        // Fit log of the uncompleted fraction; check against an exponential.
        float sx = 0, sy = 0, sxx = 0, sxy = 0, syy = 0;
        int n = 0;
        for (int i = int(ceilf(t1)); i <= int(floorf(t3)); i++) {
            float rem = 1.f - float(cell(p, mid + i) - base) / span;
            if (rem < .12f || rem > .9f)
                return SHAPE;
            float x = i - t1, y = logf(rem);
            sx += x;
            sy += y;
            sxx += x * x;
            sxy += x * y;
            syy += y * y;
            ++n;
        }
        float xx = n * sxx - sx * sx, xy = n * sxy - sx * sy, yy = n * syy - sy * sy;
        if (n < 5 || xx <= 0 || yy <= 0 || xy >= 0 || xy * xy < .975f * xx * yy)
            return SHAPE;
        width[j] = -1.38629436f * xx / xy;
        if (!j)
            v.edge = mid + int(roundf(t1 - 0.160964f * w));
    }
    if (fabsf(width[0] - width[1]) > 0.18f * (width[0] + width[1]) * 0.5f)
        return SHAPE;
    v.lo = low;
    v.hi = high;
    float scale = 1e6f / (fs * 1.38629436f);
    v.rise = width[0] * scale;
    v.fall = width[1] * scale;
    v.us = (v.rise + v.fall) * 0.5f;
    return GOOD;
}
inline bool solve(float a, float b, float& nf, float& ohm) {
    if (a <= 0 || b <= a * 1.20f)
        return false;
    nf = (b - a) * 0.1f;
    ohm = 1000.f * a / nf - 2200.f;
    return ohm >= 200 && ohm <= 48000;
}
} // namespace Transient
