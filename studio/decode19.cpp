#include "../src/app/Decode19.h"
using namespace Decode19;
#ifdef _WIN32
#define EXPORT __declspec(dllexport)
#else
#define EXPORT
#endif
extern "C" EXPORT int rx19(uint8_t* samples, int length, int mode, int rate, int baud, int inv, Log* out) {
    static_assert(sizeof(Record) == 86 && sizeof(Log) == 2760, "ABI");
    if (!samples || !out || length < 1 || length > 65536 || mode < 0 || mode >= Modes || rate < 1 ||
        rate > 100000000 || baud < 0 || baud > 3000000)
        return -1;
    out->clear();
    return decode(Mode(mode), samples, length, rate, baud, inv != 0, *out);
}
