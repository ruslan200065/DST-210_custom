#pragma once
#include <stdint.h>
#include <math.h>
namespace Analysis16 {
inline int magnitude(int x) {
    return x < 0 ? -x : x;
}
inline int mv(int x, int cpv) {
    return x >= 0 ? (x * 1000 + cpv / 2) / cpv : -((-x * 1000 + cpv / 2) / cpv);
}
inline int tolerance(int value, int target, int percent) {
    int error = value - target;
    return magnitude(error) * 100 <= target * percent ? 0 : error < 0 ? -1 : 1;
}
struct Ripple {
    int pp, rms;
    bool clip;
    void read(const uint16_t* p, int cpv) {
        int lo = 4095, hi = 0, sum = 0;
        uint64_t square = 0;
        for (int i = 0; i < 1024; i++) {
            int v = p[i];
            if (v < lo)
                lo = v;
            if (v > hi)
                hi = v;
            sum += v;
            square += v * v;
        }
        clip = lo <= 16 || hi >= 4064;
        pp = mv(hi - lo, cpv);
        uint64_t var = square * 1024 - uint64_t(sum) * sum;
        rms = int(sqrtf(float(var)) * (1000.f / 1024) / cpv + .5f);
    }
};
// Samples across adjacent DMA blocks belong to the same clock only
// when no block was missed. Durations are in acquisition ticks.
struct Timing {
    uint32_t since, shortest, longest, minPeriod, maxPeriod, periods;
    uint64_t total;
    bool high, valid, rose;
    uint32_t highTicks;
    void gap() {
        valid = rose = false;
        since = 0;
    }
    inline void edge(bool wasHigh, uint32_t length) {
        if (!length)
            return;
        if (!shortest || length < shortest)
            shortest = length;
        if (length > longest)
            longest = length;
        if (wasHigh) {
            highTicks = length;
            rose = true;
        } else if (rose) {
            uint32_t v = highTicks + length;
            if (!minPeriod || v < minPeriod)
                minPeriod = v;
            if (v > maxPeriod)
                maxPeriod = v;
            periods++;
            total += v;
            rose = false;
        }
    }
};
struct Window {
    uint32_t n, high, rises, missed, errors, maxGap;
    int lo, hi;
    void clear() {
        n = high = rises = missed = errors = maxGap = 0;
        lo = 4095;
        hi = 0;
    }
    void add(const uint16_t* p, int count, int threshold, int hyst, bool& state, uint32_t& sinceRise) {
        uint32_t up = 0, on = 0;
        int a = lo, b = hi;
        for (int i = 0; i < count; i++) {
            int v = p[i];
            if (v < a)
                a = v;
            if (v > b)
                b = v;
            if (state) {
                if (v < threshold - hyst)
                    state = false;
            } else if (v > threshold + hyst) {
                if (sinceRise > maxGap)
                    maxGap = sinceRise;
                sinceRise = 1;
                state = true;
                up++;
                on++;
                continue;
            }
            if (sinceRise && sinceRise < 2500000)
                sinceRise++;
            on += state;
        }
        lo = a;
        hi = b;
        n += count;
        high += on;
        rises += up;
    }
    uint32_t hz(uint32_t rate) const { return n ? uint32_t((uint64_t(rises) * rate + n / 2) / n) : 0; }
    int duty() const { return n ? int(high * 1000 / n) : 0; }
};
enum Kind {
    EV_START,
    EV_LOW,
    EV_HIGH,
    EV_NORMAL,
    EV_VLOST,
    EV_SILENT,
    EV_BACK,
    EV_FREQ,
    EV_AMP,
    EV_DUTY,
    EV_FRAME,
    EV_OVERRUN,
    EV_CLIP,
    EV_STABLE,
    EV_GAP
};
struct Debounce {
    int current, pending, hits;
    bool change(int v, int need = 2) {
        if (v == current) {
            hits = 0;
            return false;
        }
        if (v != pending) {
            pending = v;
            hits = 0;
        }
        if (++hits < need)
            return false;
        current = v;
        hits = 0;
        return true;
    }
};
struct Reference {
    int hz, pp, duty;
    int compare(int f, int a, int d, int pct) const {
        if (!f || a < 150)
            return EV_SILENT;
        if (magnitude(f - hz) * 100 > hz * pct + 200)
            return EV_FREQ;
        if (magnitude(a - pp) * 100 > pp * pct + 5000)
            return EV_AMP;
        if (magnitude(d - duty) > pct * 10)
            return EV_DUTY;
        return EV_STABLE;
    }
};
struct Event {
    uint32_t stamp, id;
    int32_t value, dc;
    uint8_t kind, mode, range;
};
struct Ring {
    Event items[32];
    unsigned used, head, total;
    void add(uint32_t ms, int kind, int value, int dc, int mode, int range) {
        items[head] = {ms, ++total, value, dc, uint8_t(kind), uint8_t(mode), uint8_t(range)};
        head = (head + 1) % 32;
        if (used < 32)
            used++;
    }
    const Event& at(unsigned age) const { return items[(head + 31 - age) % 32]; }
};
inline void envelope(const uint16_t* samples, uint8_t* dest) {
    for (int x = 0; x < 128; x++) {
        int lo = 255, hi = 0;
        for (int j = 0; j < 8; j++) {
            int v = samples[8 * x + j] >> 4;
            if (v < lo)
                lo = v;
            if (v > hi)
                hi = v;
        }
        dest[2 * x] = lo;
        dest[2 * x + 1] = hi;
    }
}
} // namespace Analysis16
