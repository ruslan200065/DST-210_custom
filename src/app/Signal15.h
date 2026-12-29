#pragma once
#include <stdint.h>
namespace Signal15 {
// Two order statistics per DMA block. Reject a lone outlier at either rail,
// even on a block boundary, without smoothing the data used by the decoder.
struct Levels {
    uint16_t low = 4095, high = 0, lower = 4095, upper = 0;
    uint32_t sum = 0;
    inline void add(uint16_t x) {
        sum += x;
        if (x < low) {
            if (x < lower) {
                low = lower;
                lower = x;
            } else
                low = x;
        }
        if (x > high) {
            if (x > upper) {
                high = upper;
                upper = x;
            } else
                high = x;
        }
    }
    inline void finish(uint16_t n) {
        if (n < 3) {
            low = lower;
            high = upper;
        }
    }
};
struct Watch {
    uint8_t voltage = 0, serial = 0;
    bool level(bool different, bool burst) {
        if (!different) {
            voltage = 0;
            return false;
        }
        // A burst with many crossings on a previously idle line is real
        // activity. Short bursts need not extend into the next window.
        if (burst)
            return true;
        if (voltage < 3)
            ++voltage;
        return voltage == 3;
    }
    bool frames(uint32_t good, uint32_t bad, bool rateChanged) {
        bool noisy = bad >= 4 && bad * 4 >= good + bad;
        bool moved = rateChanged && good + bad >= 4;
        if (!noisy && !moved) {
            serial = 0;
            return false;
        }
        if (serial < 2)
            ++serial;
        return serial == 2;
    }
};
inline bool pwmChanged(uint32_t hz, unsigned duty, uint32_t transitions, uint32_t n, uint32_t high,
                       uint32_t rate, uint32_t missed = 0) {
    if (!hz || !n || uint64_t(n) * hz < 12ull * rate)
        return false;
    uint32_t measured = uint32_t((uint64_t(transitions) * rate + n) / (2 * n));
    uint32_t ratio = uint32_t((uint64_t(high) * 1000) / n);
    int diff = int(ratio) - int(duty);
    // Each discontinuity could have hidden one edge. Avoid declaring a
    // slower clock if the missing edges alone could explain the difference.
    uint32_t upper = uint32_t((uint64_t(transitions + missed) * rate + n) / (2 * n));
    return upper < hz * 85 / 100 || measured > hz * 115 / 100 || diff > 80 || diff < -80;
}
} // namespace Signal15
