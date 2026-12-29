#pragma once
#include <stdint.h>
#include <string.h>
enum Application : uint8_t {
#define RX_APP(id, name, wire, cmd, panel) APP_##name = id,
#include "Applications.def"
#undef RX_APP
    APP_COUNT
};
namespace Applications {
struct Descriptor {
    const char* wire;
    const char* command;
    bool panel;
};
constexpr Descriptor catalog[] = {
#define RX_APP(id, name, wire, cmd, panel) {wire, cmd, panel},
#include "Applications.def"
#undef RX_APP
};
static_assert(sizeof(catalog) / sizeof(catalog[0]) == APP_COUNT, "Missing app");
inline bool supported(uint8_t id) {
    return id < APP_COUNT && catalog[id].panel;
}
inline const char* wireName(uint8_t id) {
    return id < APP_COUNT ? catalog[id].wire : "?";
}
inline uint8_t lookup(const char* target) {
    for (uint8_t i = 0; i < APP_COUNT; i++) {
#ifndef SCOPE_VIEW
        if (i == APP_SCOPE)
            continue;
#endif
#ifndef DMM_APP
        if (i == APP_DMM)
            continue;
#endif
        const char* name = catalog[i].command;
        if (name && !strcmp(name, target))
            return i;
    }
    return 0xff;
}
} // namespace Applications
