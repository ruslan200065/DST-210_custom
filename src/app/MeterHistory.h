#pragma once
#include <stdint.h>
#include <string.h>
#include <stdio.h>
struct MeterHistory {
    int16_t samples[60];
    uint8_t count, next, dp, pos, ac, band;
    char unit[6];
    int32_t reference;
    bool pinned;
    void reset() {
        count = next = 0;
        pinned = false;
    }
    void accept(int32_t value, uint8_t digits, uint8_t knob, uint8_t kind, const char* u) {
        if (dp != digits || pos != knob || ac != kind || strcmp(unit, u))
            reset();
        dp = digits;
        pos = knob;
        ac = kind;
        snprintf(unit, sizeof(unit), "%s", u);
        samples[next] = value;
        next = (next + 1) % 60;
        if (count < 60)
            ++count;
    }
    int32_t at(int i) const { return samples[(next + 60 - count + i) % 60]; }
    int32_t last() const { return at(count - 1); }
    void pin() {
        if (count) {
            reference = last();
            pinned = true;
        }
    }
    int limit() const {
        const int limits[] = {1, 2, 5, 10};
        return limits[band % 4];
    }
    int32_t magnitude() const { return reference < 0 ? -reference : reference; }
    int32_t delta() const { return last() - reference; }
    bool within() const { return (delta() < 0 ? -delta() : delta()) * 100 <= magnitude() * limit(); }
    void number(char* out, int32_t n) const {
        long d = 1;
        for (int i = 0; i < dp; i++)
            d *= 10;
        long v = n < 0 ? -n : n;
        if (dp)
            snprintf(out, 16, "%s%ld.%0*ld", n < 0 ? "-" : "", v / d, dp, v % d);
        else
            snprintf(out, 16, "%ld", (long)n);
    }
};
