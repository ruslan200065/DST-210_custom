#pragma once
#include <stdint.h>
// The same bank as Scope::BUF. On the 96 KiB option leave 8 KiB for
// the top of RAM. Only the current app owns this area. Enable liveScreen
// before writing here and restore it when leaving; never store pointers
// into it in asynchronous callbacks after leaving the app.
namespace Work16 {
template <class T> inline T& region() {
    static_assert(sizeof(T) <= 24576, "app exceeds shared workspace");
    return *reinterpret_cast<T*>(0x20010000u);
}
} // namespace Work16
