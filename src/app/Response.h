#pragma once
#include <stdint.h>
#include <math.h>
namespace Response {
static const uint16_t hz[] = {50,  75,   100,  150,  200,  300,  400,  500,  600,
                              800, 1000, 1500, 2000, 3000, 4000, 5000, 6000, 8000};
constexpr int N = sizeof(hz) / sizeof(*hz);
static const int16_t sine[100] = {
    0,    63,   125,  187,  249,  309,  368,  426,   482,  536,  588,  637,  685,  729,  771,  809,  844,
    876,  905,  930,  951,  969,  982,  992,  998,   1000, 998,  992,  982,  969,  951,  930,  905,  876,
    844,  809,  771,  729,  685,  637,  588,  536,   482,  426,  368,  309,  249,  187,  125,  63,   0,
    -63,  -125, -187, -249, -309, -368, -426, -482,  -536, -588, -637, -685, -729, -771, -809, -844, -876,
    -905, -930, -951, -969, -982, -992, -998, -1000, -998, -992, -982, -969, -951, -930, -905, -876, -844,
    -809, -771, -729, -685, -637, -588, -536, -482,  -426, -368, -309, -249, -187, -125, -63};
inline float fundamental(const uint16_t* p, int stride) {
    // 1000 samples contain 10 or 40 complete cycles. DC cancels.
    int64_t x = 0, y = 0;
    int32_t sum = 0, sx = 0, sy = 0;
    for (int i = 0, k = 0; i < 1000; i++, k = (k + stride) % 100) {
        int v = (int)p[i] - 2048;
        int u = sine[k], w = sine[(k + 25) % 100];
        sum += v;
        sx += u;
        sy += w;
        x += v * u;
        y += v * w;
    }
    x -= int64_t(sum) * sx / 1000;
    y -= int64_t(sum) * sy / 1000;
    return sqrtf(float(x) * x + float(y) * y) / 500000.f;
}
inline float median(float a, float b, float c) {
    if (a > b) {
        float q = a;
        a = b;
        b = q;
    }
    return c < a ? a : c > b ? b : c;
}
inline int crossing(const float* db) {
    // First descending -3 dB crossing relative to the direct connection.
    for (int i = 1; i < N; i++) {
        if (db[i - 1] > -3 && db[i] <= -3 && db[i] > -90) {
            float t = (db[i - 1] + 3) / (db[i - 1] - db[i]);
            return int(hz[i - 1] * powf(float(hz[i]) / hz[i - 1], t) + 0.5f);
        }
    }
    return 0;
}
} // namespace Response
