// Arrows select a tile, MODE changes page, AUTO shows contextual help.
// Long OK pins a favorite for this session. Long MODE opens favorites.
#ifndef MENU_H
#define MENU_H

#include "Lcd.h"
#include <stdint.h>
#include "Build.h"

namespace Menu {

#ifdef NO_USB_SENDER
// The values are dispatch tokens, independent of the tile order.
// The scope (Scope.h, SCOPE_VIEW) and the multimeter (MeterView.h, DMM_APP)
// where the build has them.
enum : int8_t {
    ITEM_INSP,
    ITEM_TESTER,
    ITEM_LOCK,
#ifdef SCOPE_VIEW
    ITEM_SCOPE,
#endif
    ITEM_LOG,
#ifdef DMM_APP
    ITEM_DMM,
#endif
    ITEM_SET,
#ifndef SCOPE_VIEW
    ITEM_SCOPE = -1,
#endif
#ifndef DMM_APP
    ITEM_DMM = -1
#endif
};
#else
const int8_t ITEM_TESTER = 0;
const int8_t ITEM_INSP = 1;
const int8_t ITEM_TTL = 2;
const int8_t ITEM_SET = 3;
const int8_t ITEM_LOG = -1; // no room for a fifth
const int8_t ITEM_SCOPE = -1;
const int8_t ITEM_DMM = -1;
const int8_t ITEM_GAME = -1;
const int8_t ITEM_LOCK = -1;
#endif

// The check of the tester's image in flash (main.cpp): 1 whole, -1 not, 0 not
// checked (from RAM, or a file made without the length and CRC).
extern int8_t image;

void outputBadge(Lcd&, int);
void draw(Lcd& tft);
int8_t poll(Lcd& tft); // the item started, or -1
void about(Lcd& tft);  // splash at power-up

} // namespace Menu
#endif
