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
