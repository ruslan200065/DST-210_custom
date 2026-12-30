// Compiled by test_menu.py with the shipping menu, settings and key handling.
#include <initializer_list>
#include "Arduino.h"
#include "Lcd.h"
#include "Theme.cpp"
#include "Config.cpp"
#include "Keys.cpp"
#include "Menu.cpp"
#include "SetApp.cpp"
#include "Workshop.cpp"
#include "RxNav.h"
#include "navigation.inc"
namespace Gen {
void apply() {
    assert(false);
}
} // namespace Gen
namespace Meter {
void begin() {
    assert(false);
}
uint8_t position() {
    return 0;
}
} // namespace Meter
namespace Dmm {
void clear() {
    assert(false);
}
const Reading& reading() {
    static Reading r{};
    return r;
}
const Figures& figures() {
    static Figures f{};
    return f;
}
bool hazard() {
    return false;
}
} // namespace Dmm
using namespace Menu;
Lcd t;

int key(int k, int ms = 60) {
    now += 100;
    assert(poll(t) == -1);
    Pins::held = Keys::PIN[k];
    int a = poll(t);
    now += ms;
    int b = poll(t);
    Pins::held = -1;
    int c = poll(t);
    assert((a >= 0) + (b >= 0) + (c >= 0) <= 1);
    return a >= 0 ? a : b >= 0 ? b : c;
}
void preview(const char* name) {
    printf("FILE %s\n", name);
    capture = true;
    draw(t);
    capture = false;
}

int main() {
    image = 1;
    assert(Theme::count() == 15 && Theme::idx == Theme::AURORA);
    assert(!strcmp(Theme::LIST[0].name, "Polar") && !strcmp(Theme::LIST[11].name, "DMM"));
    Keys::sync();
    preview("menu");
    for (unsigned i = 0; i < COUNT; i++) {
        assert(selected == i);
        assert(strlen(names[i]) <= 11 && strlen(guides[i].summary) <= 47 && strlen(guides[i].tip) <= 47);

        assert(key(Keys::AUTO) < 0 && hints);
        if (i == 1)
            preview("guide");
        assert(key(Keys::OK) == items[i] && !hints);
        draw(t);
        int before = t.redraws;
        assert(key(Keys::RIGHT) < 0);
        // No full-screen repaint for adjacent tiles on the same page.
        assert(t.redraws == before + int(i % PAGE == PAGE - 1));
    }
    assert(selected == 0);
    for (int i = 1; i <= 5; i++) {
        assert(key(Keys::MODE) < 0);
        assert(selected == i % 5 * 6);
    }
    assert(key(Keys::MODE, 750) < 0 && quick && !pinned);
    assert(key(Keys::OK) < 0 && key(Keys::AUTO) < 0);
    assert(key(Keys::MODE) < 0 && !quick);
    // A held OK must never open the selected mode on release.
    for (int index : {0, 1, 20, 21, 24, 28}) {
        selected = index;
        assert(key(Keys::OK, 720) < 0 && pinAt(index) < PAGE);
    }
    selected = 29;
    assert(key(Keys::OK, 720) < 0 && notice == FULL && pinned == PAGE);
    assert(key(Keys::MODE, 720) < 0 && quick && selected == 0);
    assert(key(Keys::RIGHT) < 0 && selected == 1);
    assert(key(Keys::DOWN) < 0 && selected == 21);
    preview("favorites");
    assert(key(Keys::OK) == items[21]);
    while (pinned) {
        auto old = pinned;
        assert(key(Keys::OK, 750) < 0 && pinned == old - 1);
        assert(key(Keys::UP) < 0);
    }
    assert(key(Keys::MODE) < 0 && !quick);
    selected = 18;
    Theme::idx = 13;
    preview("daylight");
    outputBadge(t, 10000);
    selected = 24;
    Theme::idx = 14;
    preview("iris");
    capture = true;
    printf("FILE settings\n");
    Settings::enter(t, 16384);
    RX::finish(t, 4);
    capture = false;
    for (int i = 0; i < 15; i++) {
        Keys::route(Keys::RIGHT, Keys::SHORT);
        assert(Settings::poll(t) == Settings::STAY);
        assert(Theme::idx == i);
        uint32_t record[4];
        Config::pack(record);
        assert((record[1] & 255) == unsigned(i));
    }
    for (int i = 0; i < Settings::NROW; i++) {
        Keys::route(Keys::DOWN, Keys::SHORT);
        assert(Settings::poll(t) == Settings::STAY);
    }
    for (int i = 1; i <= 33; i++) {
        RX::init(i);
        for (int p = 0; p < RX::count; p++) {
            RX::pos = p;
            RX::dirty = true;
            RX::finish(t, i);
        }
    }
    Theme::idx = Theme::AURORA;
    assert(fabs(Bench::powerW(0, 5000, 1000) - 0.025) < 1e-10);
    assert(fabs(Bench::powerW(1, 10, 1000) - 0.1) < 1e-10);
    assert(fabs(Bench::powerW(2, 5000, 10) - 0.05) < 1e-10);
    assert(Bench::result(12, 0, 5000, 1000, 2000) == 3333);
    assert(fabs(Bench::compute(17, 1000, 2000) - 2000.0 / 3) < 1e-10);
    assert(Bench::result(13, 0, 5000, 2000, 10) == 300);
    assert(Bench::ledE24(3000, 10) == 3300);
    assert(Bench::ledE24(3135, 10) == 3300 && Bench::ledE24(3136, 10) == 3600);
    assert(Bench::ledE24(0, 1) == 0 && Bench::ledE24(1, 0) == 0);
    assert(Bench::ledE24(999999, 1) == 11000000 && Bench::ledE24(1, 999999) == 10);
    for (long mv = 1; mv < 1000000; mv += 31) {
        for (long ma : {1L, 5L, 10L, 27L, 110L, 701L, 999999L}) {
            const auto nominal = Bench::ledE24(mv, ma);
            assert(95LL * ma * nominal >= 1000LL * mv);
        }
    }
    for (int id : {11, 12, 13}) {
        capture = true;
        printf("FILE %s\n", id == 11 ? "ohm" : id == 12 ? "divider" : "led");
        Workshop::enter(t, id);
        RX::finish(t, id);
        capture = false;
        for (int mode = 0; mode < 3; mode++) {
            Workshop::mode = mode;
            for (int mask = 0; mask < 8; mask++) {
                for (int n = 0; n < 3; n++)
                    Workshop::values[n] = (mask & (1 << n)) ? 999999 : 1;
                Workshop::render(t);
            }
        }
    }
    puts("PASS P(W), divider, E24, 225813 tolerance cases and calculator display limits");
    puts("PASS 30 tiles and guides, favorites, short/long presses, partial redraw, color settings, bounds");
}
