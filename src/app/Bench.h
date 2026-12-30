#pragma once
#include <stdint.h>
namespace Bench {
inline long long result(int id, int mode, long a, long b, long c) {
    // mV, mA and ohms. Round to nearest, except LED resistance rounds up.
    if (b <= 0 || c <= 0)
        return -1;
    if (id == 11)
        return mode == 0 ? (a + b / 2) / b : mode == 1 ? (long long)a * b : (a + b / 2) / b;
    if (id == 12)
        return ((long long)a * c + (b + c) / 2) / (b + c);
    if (id == 13 && a > b)
        return (a - b + c - 1) / c;
    return -1;
}
// Workshop inputs use mV, mA and ohms, each limited to 1..999999.
// Power in watts for U/R, I*R and U/I. Preserve fractions before rounding.
inline double powerW(int mode, double a, double b) {
    return (mode == 0 ? a * a / b : mode == 1 ? a * a * b : a * b) * 1e-6;
}

// Lowest E24 resistor at or above 1 ohm whose -5% endpoint still
// satisfies R >= drop/current. Return tenths of an ohm, zero if invalid.
// Uses integer comparisons even at an exact E24 boundary.
inline uint32_t ledE24(long dropMv, long currentMa) {
    if (dropMv <= 0 || currentMa <= 0 || dropMv > 999999 || currentMa > 999999)
        return 0;
    static const uint8_t values[] = {10, 11, 12, 13, 15, 16, 18, 20, 22, 24, 27, 30,
                                     33, 36, 39, 43, 47, 51, 56, 62, 68, 75, 82, 91};
    const uint32_t scale = 95u * currentMa;
    const uint32_t required = (1000u * dropMv + scale - 1) / scale;
    uint32_t decade = 1;
    while (91u * decade < required)
        decade *= 10;
    for (uint8_t n : values)
        if (n * decade >= required)
            return n * decade;
    return 0;
}

struct Rail {
    int32_t low, high;
    uint32_t events;
    bool have, out;
    void clear() {
        events = 0;
        have = out = false;
    }
    void sample(int32_t v, int32_t target, int pct) {
        if (!have || v < low)
            low = v;
        if (!have || v > high)
            high = v;
        bool bad = (int64_t)v * 100 < (int64_t)target * (100 - pct) ||
                   (int64_t)v * 100 > (int64_t)target * (100 + pct);
        if (bad && !out)
            ++events;
        out = bad;
        have = true;
    }
};
} // namespace Bench

#include <math.h>
namespace Bench {
inline double compute(int id, double a, double b) {
    const double tau = 6.283185307179586;
    switch (id) {
    case 15:
        return 1e9 / (tau * a * b);
    case 16:
        return 1e9 / (tau * sqrt(a * b));
    case 17:
        return a * b / (a + b);
    case 18:
        return b / (100 * a);
    case 19: {
        double farads = a * 1e-12;
        for (int i = 0; i < (int)b; i++)
            farads *= 10;
        return farads;
    }
    default:
        return 0;
    }
}
} // namespace Bench
