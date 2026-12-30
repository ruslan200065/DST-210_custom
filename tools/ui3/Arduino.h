#pragma once
#include <cassert>
#include <cstdio>
#include <cstring>
#include <cstdint>
static unsigned now;
inline unsigned millis() {
    return now;
}
inline void delay(unsigned d) {
    now += d;
}

// Active-low switches. Exercise the firmware debounce and long-press logic.
#define PINS_H
#define PIN_A(n) (n)
#define PIN_B(n) (n)
#define PIN_C(n) (n)
#define PIN_D(n) (n)
namespace Pins {
using Pin = int;
int held = -1;
bool read(Pin pin) {
    return held != pin;
}
void inputPullUp(Pin) {}
} // namespace Pins
