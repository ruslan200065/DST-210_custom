#pragma once
#include <stdint.h>
#include <stdio.h>
#include <string.h>

// Bounded, read-only protocol parsers. Input is a normalized 0/1 capture.
// Keep the UI, ADC and link outside this file so test vectors run on the host.
namespace Decode19 {
enum Mode {
    Can,
    Lin,
    Uart,
    Modbus,
    Nmea,
    Midi,
    Sbus,
    Crsf,
    Ibus,
    Dmx,
    Nec,
    Sony,
    Dht11,
    Dht22,
    Ws2812,
    OneWire,
    Pwm,
    Modes
};
static const char* const names[] = {"CAN 2.0", "LIN",   "UART 8N1", "Modbus RTU", "NMEA 0183", "MIDI",
                                    "SBUS",    "CRSF",  "iBUS",     "DMX512",     "NEC",       "Sony SIRC",
                                    "DHT11",   "DHT22", "WS2812B",  "1-Wire ROM", "PWM"};
static_assert(sizeof(names) / sizeof(*names) == Modes, "protocol names");
struct Record {
    char title[27], detail[50];
    uint8_t bytes[8], len;
};
struct Log {
    Record row[32];
    uint32_t count, errors;
    void clear() { count = errors = 0; }
    const Record& at(unsigned age) const { return row[(count - 1 - age) & 31]; }
    Record& add(const uint8_t* src, unsigned len) {
        Record& r = row[count++ & 31];
        r = Record{};
        r.len = len > 8 ? 8 : len;
        if (r.len)
            memcpy(r.bytes, src, r.len);
        return r;
    }
};
inline uint32_t field(const uint8_t* b, int start, int width) {
    uint32_t v = 0;
    for (int i = 0; i < width; i++)
        v = (v << 1) | b[start + i];
    return v;
}
inline uint16_t crc15(const uint8_t* bits, int n) {
    uint16_t c = 0;
    for (int i = 0; i < n; i++) {
        bool flip = ((c >> 14) ^ bits[i]) & 1;
        c = (c << 1) & 32767;
        if (flip)
            c ^= 0x4599;
    }
    return c;
}
// Parse a candidate at SOF. The stuff rule continues through the last CRC bit.
// Return 0 for partial windows, -1 for malformed candidates, 1 for valid frames.
inline int canFrame(const uint8_t* raw, int n, Log& log) {
    uint8_t b[118];
    int same = 0, last = -1, used = 0, need = 14, idx = 0;
    int header = 0, dlc = 0, size = 0;
    bool ext = false, rtr = false;
    while (used < need || same == 5) {
        if (idx >= n)
            return 0;
        int bit = raw[idx++];
        if (same == 5) {
            if (bit == last)
                return -1;
            same = 1;
            last = bit;
            continue;
        }
        same = bit == last ? same + 1 : 1;
        last = bit;
        b[used++] = bit;
        if (used == 14) {
            ext = b[13];
            if (b[0] || (ext && !b[12]))
                return -1;
            need = header = ext ? 39 : 19;
        }
        if (used == header) {
            if (b[header - 5] || (ext && b[33]))
                return -1; // reserved, excludes FD
            rtr = b[ext ? 32 : 12];
            dlc = field(b, header - 4, 4);
            size = rtr ? 0 : dlc > 8 ? 8 : dlc;
            need = header + 8 * size + 15;
        }
    }
    if (n - idx < 10)
        return 0;
    for (int j = 0; j < 10; j++)
        if (j != 1 && !raw[idx + j])
            return -1;
    if (crc15(b, need - 15) != field(b, need - 15, 15))
        return -1;
    uint32_t id = field(b, 1, 11);
    if (ext)
        id = (id << 18) | field(b, 14, 18);
    uint8_t data[8] = {};
    for (int j = 0; j < size; j++)
        data[j] = field(b, header + 8 * j, 8);
    Record& r = log.add(data, size);
    snprintf(r.title, sizeof r.title, ext ? "EXT %08lX" : "STD %03lX", (unsigned long)id);
    snprintf(r.detail, sizeof r.detail, "%s DLC %d   CRC OK   %s", rtr ? "RTR" : "DATA", dlc,
             raw[idx + 1] ? "NO ACK" : "ACK");
    // Interpret only single-frame, positive service 01 replies on OBD response IDs.
    // Generic CAN IDs and multi-frame traffic remain raw.
    bool obd = ext ? (id >> 8) == 0x18daf1 : (id >= 0x7e8 && id <= 0x7ef);
    if (obd && size >= 4 && data[1] == 0x41 && data[0] < size) {
        char value[22] = {};
        if (data[0] == 4 && data[2] == 0x0c) {
            unsigned q = data[3] * 256u + data[4];
            snprintf(value, sizeof value, "%u.%02u rpm", q / 4, 25 * (q % 4));
        } else if (data[0] == 3) {
            switch (data[2]) {
            case 0x05:
                snprintf(value, sizeof value, "ECT %d C", int(data[3]) - 40);
                break;
            case 0x0d:
                snprintf(value, sizeof value, "%u km/h", data[3]);
                break;
            case 0x0f:
                snprintf(value, sizeof value, "IAT %d C", int(data[3]) - 40);
                break;
            case 0x0b:
                snprintf(value, sizeof value, "MAP %u kPa", data[3]);
                break;
            case 0x11:
                snprintf(value, sizeof value, "TPS %u %%", (data[3] * 100 + 127) / 255);
                break;
            }
        }
        if (value[0])
            snprintf(r.detail, sizeof r.detail, "DLC %d CRC OK %s  OBD %s", dlc,
                     raw[idx + 1] ? "NO ACK" : "ACK", value);
    }
    return 1;
}
struct Trace {
    const uint8_t* d;
    int n;
    uint32_t fs;
    int end(int i) const {
        int j = i + 1;
        while (j < n && d[j] == d[i])
            j++;
        return j;
    }
    int us(int len) const { return int((uint64_t(len) * 1000000 + fs / 2) / fs); }
    void can(uint32_t rate, Log& log) const {
        if (!rate || fs < rate * 6)
            return;
        uint8_t raw[180];
        int nr = 0;
        bool active = false;
        for (int i = 0, j; i < n; i = j) {
            j = end(i);
            unsigned k = (uint64_t(j - i) * rate + fs / 2) / fs;
            if (d[i] && k >= 7) {
                if (active) {
                    while (k && nr < 180) {
                        raw[nr++] = 1;
                        k--;
                    }
                    if (nr >= 40 && canFrame(raw, nr, log) < 0)
                        log.errors++;
                }
                active = true;
                nr = 0;
            } else if (active) {
                if (!k || k > 6 || nr + int(k) > 180) {
                    active = false;
                    continue;
                }
                while (k--)
                    raw[nr++] = d[i];
            }
        }
    }
    void pulses(Mode mode, Log& log) const;
    void serial(Mode mode, uint32_t rate, Log& log) const;
};
inline uint16_t crc16(const uint8_t* p, int n) {
    uint16_t c = 0xffff;
    while (n--) {
        c ^= *p++;
        for (int i = 0; i < 8; i++)
            c = (c & 1) ? (c >> 1) ^ 0xa001 : c >> 1;
    }
    return c;
}
inline uint8_t crc8(const uint8_t* p, int n, bool dallas) {
    uint8_t c = 0;
    while (n--) {
        c ^= *p++;
        for (int i = 0; i < 8; i++) {
            if (dallas)
                c = (c & 1) ? (c >> 1) ^ 0x8c : c >> 1;
            else
                c = (c & 128) ? (c << 1) ^ 0xd5 : c << 1;
        }
    }
    return c;
}
inline int hexDigit(uint8_t x) {
    if (x >= '0' && x <= '9')
        return x - '0';
    x |= 32;
    return x >= 'a' && x <= 'f' ? x - 'a' + 10 : -1;
}
inline void channels(Record& r, const uint8_t* p, int bits) {
    unsigned v[4] = {};
    for (int i = 0; i < 4; i++)
        for (int j = 0; j < bits; j++) {
            int k = i * bits + j;
            v[i] |= ((p[k / 8] >> (k % 8)) & 1u) << j;
        }
    snprintf(r.detail, sizeof r.detail, "CH1-4   %u  %u  %u  %u", v[0], v[1], v[2], v[3]);
}
inline bool linSum(const uint8_t* b, int n, int seed) {
    int sum = seed;
    for (int i = 0; i < n; i++) {
        sum += b[i];
        if (sum > 255)
            sum -= 255;
    }
    return sum == 255;
}
inline void parseBytes(Mode mode, const uint8_t* b, int n, bool brk, Log& log) {
    if (!n)
        return;
    if (mode == Uart) {
        for (int i = 0; i < n; i += 8) {
            Record& r = log.add(b + i, n - i);
            strcpy(r.title, "UART 8N1");
            for (int j = 0; j < r.len; j++)
                r.detail[j] = b[i + j] >= 32 && b[i + j] <= 126 ? b[i + j] : '.';
        }
    } else if (mode == Lin && brk && n >= 4 && n <= 11 && b[0] == 0x55) {
        int pid = b[1], id = pid & 63;
        int p0 = (id ^ (id >> 1) ^ (id >> 2) ^ (id >> 4)) & 1;
        int p1 = (1 ^ (id >> 1) ^ (id >> 3) ^ (id >> 4) ^ (id >> 5)) & 1;
        bool enhanced = id != 60 && id != 61 && linSum(b + 2, n - 2, pid);
        if (pid != (id | (p0 << 6) | (p1 << 7)) || (!enhanced && !linSum(b + 2, n - 2, 0))) {
            log.errors++;
            return;
        }
        Record& r = log.add(b + 2, n - 3);
        snprintf(r.title, sizeof r.title, "LIN ID %02X", id);
        snprintf(r.detail, sizeof r.detail, "PID %02X   %s SUM OK", pid, enhanced ? "ENH" : "CLASSIC");
    } else if (mode == Modbus && n >= 4) {
        if (crc16(b, n)) {
            log.errors++;
            return;
        }
        Record& r = log.add(b + 2, n - 4);
        snprintf(r.title, sizeof r.title, "RTU %u / %02X", b[0], b[1]);
        snprintf(r.detail, sizeof r.detail, "CRC16 OK    %d B    %s", n, b[1] & 128 ? "EXCEPTION" : "DATA");
    } else if (mode == Dmx && brk && n >= 2) {
        Record& r = log.add(b + 1, n - 1);
        snprintf(r.title, sizeof r.title, "DMX SC %02X", b[0]);
        snprintf(r.detail, sizeof r.detail, "CH 1-%d   first slots only", r.len);
    } else if (mode == Midi) {
        int status = 0, num = 0;
        uint8_t v[2];
        for (int i = 0; i < n; i++) {
            if (b[i] >= 0xf8)
                continue;
            if (b[i] >= 128) {
                status = b[i] < 240 ? b[i] : 0;
                num = 0;
                continue;
            }
            if (!status)
                continue;
            v[num++] = b[i];
            int kind = status >> 4;
            if (num < 2 && kind != 12 && kind != 13)
                continue;
            static const char* const what[] = {"OFF", "ON", "POLY", "CC", "PROG", "AT", "BEND"};
            Record& r = log.add(v, num);
            snprintf(r.title, sizeof r.title, "%s CH%u", what[(kind == 9 && !v[1] ? 8 : kind) - 8],
                     1 + (status & 15));
            if (num == 2)
                snprintf(r.detail, sizeof r.detail, "MIDI   %u   %u", v[0], v[1]);
            else
                snprintf(r.detail, sizeof r.detail, "MIDI   %u", v[0]);
            num = 0;
        }
    } else
        for (int i = 0; i < n; i++) {
            const uint8_t* p = b + i;
            int left = n - i;
            if (mode == Nmea && (*p == '$' || *p == '!') && left >= 10) {
                int k = 1;
                uint8_t sum = 0;
                while (k < left && p[k] != '*' && p[k] >= 32 && p[k] < 127 && p[k] != '$')
                    sum ^= p[k++];
                if (k < 6 || k + 2 >= left || p[k] != '*')
                    continue;
                if (hexDigit(p[k + 1]) != (sum >> 4) || hexDigit(p[k + 2]) != (sum & 15)) {
                    log.errors++;
                    continue;
                }
                Record& r = log.add(p, k);
                snprintf(r.title, sizeof r.title, "%.6s OK", (const char*)p);
                int size = k - 6 < 46 ? k - 6 : 46;
                memcpy(r.detail, p + 6, size);
                i += k + 2;
            } else if (mode == Sbus && *p == 15 && left >= 25 && p[24] == 0 && !(p[23] & 0xf0)) {
                Record& r = log.add(p + 1, 8);
                strcpy(r.title, p[23] & 8 ? "SBUS FAILSAFE" : p[23] & 4 ? "SBUS LOST" : "SBUS");
                channels(r, p + 1, 11);
                i += 24;
            } else if (mode == Ibus && left >= 32 && *p == 32 && p[1] == 64) {
                uint16_t c = 65535;
                for (int j = 0; j < 30; j++)
                    c -= p[j];
                if (c != (p[30] | p[31] << 8)) {
                    log.errors++;
                    continue;
                }
                Record& r = log.add(p + 2, 8);
                strcpy(r.title, "iBUS SUM OK");
                channels(r, p + 2, 16);
                i += 31;
            } else if (mode == Crsf && left >= 4 &&
                       (*p == 0xc8 || *p == 0xea || *p == 0xee || *p == 0xec || *p == 0x00)) {
                int len = p[1];
                if (len < 2 || len > 62 || len + 2 > left)
                    continue;
                if (crc8(p + 2, len - 1, false) != p[len + 1]) {
                    log.errors++;
                    continue;
                }
                Record& r = log.add(p + 3, len - 2);
                snprintf(r.title, sizeof r.title, "CRSF %02X", p[2]);
                if (p[2] == 0x16 && len == 24)
                    channels(r, p + 3, 11);
                else
                    snprintf(r.detail, sizeof r.detail, "CRC8 OK   %d B", len - 2);
                i += len + 1;
            }
        }
}

inline void Trace::serial(Mode mode, uint32_t rate, Log& log) const {
    if (!rate || fs < rate * 6)
        return;
    const uint32_t step = (uint64_t(fs) * 256 + rate / 2) / rate;
    const int bits = mode == Sbus ? 12 : mode == Dmx ? 11 : 10;
    uint8_t bytes[256];
    int used = 0, previous = -1;
    bool brk = false, overflow = false;
    auto flush = [&]() {
        if (!overflow)
            parseBytes(mode, bytes, used, brk, log);
        used = 0;
        overflow = false;
        brk = false;
    };
    for (int i = 1; i < n; i++) {
        if (d[i] || !d[i - 1])
            continue;
        int low = end(i) - i;
        bool isBreak = (mode == Lin && uint32_t(low) * 256 >= step * 13) || (mode == Dmx && us(low) >= 88);
        if (isBreak) {
            flush();
            brk = true;
            i += low - 1;
            previous = -1;
            continue;
        }
        if (mode != Lin && mode != Dmx && previous >= 0 && uint32_t(i - previous) * 256 > step * (bits + 34))
            flush();
        auto sample = [&](int bit) { return i + int((step * (bit * 2 + 1)) >> 9); };
        if (sample(bits - 1) >= n)
            break;
        uint8_t value = 0;
        int parity = 0;
        for (int k = 0; k < 8; k++) {
            int x = d[sample(1 + k)];
            value |= x << k;
            parity ^= x;
        }
        if (d[sample(0)] || !d[sample(bits - 1)] || (bits > 10 && !d[sample(bits - 2)]) ||
            (mode == Sbus && d[sample(9)] != parity)) {
            if (mode == Lin || mode == Dmx)
                brk = false;
            flush();
            previous = -1;
            continue;
        }
        if (used == 256) {
            if (mode == Uart || mode == Midi)
                flush();
            else if (mode != Dmx)
                overflow = true;
        }
        if (used < 256)
            bytes[used++] = value;
        previous = i;
        i = sample(bits - 1);
    }
    flush();
}
inline bool between(int x, int a, int b) {
    return x >= a && x <= b;
}
inline void Trace::pulses(Mode mode, Log& log) const {
    int bits = -1;
    uint8_t data[9] = {};
    int prev = -1;
    auto reset = [&]() {
        bits = 0;
        memset(data, 0, sizeof data);
    };
    for (int i = 0, j; i < n; i = j) {
        j = end(i);
        if (j >= n)
            break;
        if (mode == Pwm) {
            if (!d[i] || !i)
                continue;
            int k = end(j);
            if (k == n)
                break;
            uint32_t hz = fs / (k - i);
            unsigned duty = (j - i) * 1000u / (k - i);
            Record& r = log.add(nullptr, 0);
            snprintf(r.title, sizeof r.title, "%lu Hz", (unsigned long)hz);
            snprintf(r.detail, sizeof r.detail, "%u.%u %%   H %d us   L %d us", duty / 10, duty % 10,
                     us(j - i), us(k - j));
            return;
        }
        if (mode == Ws2812) {
            if (!d[i]) {
                if (us(j - i) >= 50)
                    reset();
                continue;
            }
            if (bits < 0)
                continue;
            int ns = (uint64_t(j - i) * 1000000000 + fs / 2) / fs;
            if (!between(ns, 180, 1050) ||
                (bits && prev >= 0 && !between(int((uint64_t(i - prev) * 1000000000) / fs), 950, 1550))) {
                bits = -1;
                continue;
            }
            prev = i;
            data[bits / 8] = (data[bits / 8] << 1) | (ns >= 600);
            if (++bits == 24) {
                Record& r = log.add(data, 3);
                snprintf(r.title, sizeof r.title, "#%02X%02X%02X", data[1], data[0], data[2]);
                snprintf(r.detail, sizeof r.detail, "GRB    R %d    G %d    B %d", data[1], data[0], data[2]);
                reset();
            }
            continue;
        }
        if (d[i])
            continue;
        int k = end(j), lo = us(j - i), hi = us(k - j);
        if (mode == OneWire) {
            if (lo >= 450) {
                bits = -2;
                continue;
            }
            if (bits == -2) {
                if (between(lo, 55, 260))
                    reset();
                else
                    bits = -1;
                continue;
            }
            if (bits < 0)
                continue;
            if (lo > 125 || !lo) {
                bits = -1;
                continue;
            }
            if (lo < 25)
                data[bits / 8] |= 1 << (bits % 8);
            if (++bits == 8 && data[0] != 0x33 && data[0] != 0x55)
                bits = -1;
            if (bits == 72) {
                if (!crc8(data + 1, 8, true)) {
                    Record& r = log.add(data + 1, 8);
                    strcpy(r.title, data[0] == 0x33 ? "READ ROM" : "MATCH ROM");
                    snprintf(r.detail, sizeof r.detail, "1-Wire   Family %02X   CRC OK", data[1]);
                } else
                    log.errors++;
                bits = -1;
            }
            continue;
        }
        if (mode == Nec) {
            if (between(lo, 7900, 10100) && between(hi, 3800, 5100)) {
                reset();
                continue;
            }
            if (bits < 0)
                continue;
            if (!between(lo, 310, 850) || (!between(hi, 300, 850) && !between(hi, 1250, 2100)) || k == n) {
                bits = -1;
                continue;
            }
            if (hi > 1000)
                data[bits / 8] |= 1 << (bits % 8);
            if (++bits == 32) {
                if ((data[2] ^ data[3]) == 255) {
                    Record& r = log.add(data, 4);
                    int addr = data[0] + ((data[0] ^ data[1]) == 255 ? 0 : data[1] * 256);
                    snprintf(r.title, sizeof r.title, "NEC %04X", addr);
                    snprintf(r.detail, sizeof r.detail, "CMD %02X   INV OK", data[2]);
                } else
                    log.errors++;
                bits = -1;
            }
        } else if (mode == Sony) {
            if (between(lo, 2050, 2750) && between(hi, 380, 850)) {
                reset();
                continue;
            }
            if (bits < 0)
                continue;
            if (!between(lo, 380, 800) && !between(lo, 950, 1450)) {
                bits = -1;
                continue;
            }
            if (lo >= 950)
                data[bits / 8] |= 1 << (bits % 8);
            bits++;
            if (hi > 1800) {
                if (bits == 12 || bits == 15 || bits == 20) {
                    Record& r = log.add(data, (bits + 7) / 8);
                    snprintf(r.title, sizeof r.title, "SIRC %d", bits);
                    snprintf(r.detail, sizeof r.detail, "CMD %02X   ADDR %02X", data[0] & 127,
                             ((data[1] << 1) | (data[0] >> 7)) & (bits == 15 ? 255 : 31));
                }
                bits = -1;
            } else if (bits >= 20 || !between(hi, 380, 850))
                bits = -1;
        } else if (mode == Dht11 || mode == Dht22) {
            if (between(lo, 68, 100) && between(hi, 60, 105)) {
                reset();
                continue;
            }
            if (bits < 0)
                continue;
            if (!between(lo, 32, 65) || !between(hi, 14, 95) || k == n) {
                bits = -1;
                continue;
            }
            data[bits / 8] = (data[bits / 8] << 1) | (hi > 48);
            if (++bits == 40) {
                int h = mode == Dht22 ? data[0] * 256 + data[1] : data[0] * 10 + data[1];
                int t = mode == Dht22 ? (data[2] & 127) * 256 + data[3] : data[2] * 10 + (data[3] & 127);
                bool neg = (mode == Dht22 ? data[2] : data[3]) & 128;
                if (uint8_t(data[0] + data[1] + data[2] + data[3]) == data[4] && h <= 1000 && t <= 850) {
                    Record& r = log.add(data, 5);
                    snprintf(r.title, sizeof r.title, "%s%d.%d C", neg ? "-" : "", t / 10, t % 10);
                    snprintf(r.detail, sizeof r.detail, "RH %d.%d %%   SUM OK", h / 10, h % 10);
                } else
                    log.errors++;
                bits = -1;
            }
        }
    }
}
enum Status { Good, Flat, Clipped, Slow };
inline Status decode(Mode mode, uint8_t* raw, int n, uint32_t fs, uint32_t baud, bool inv, Log& log) {
    if ((mode == Ws2812 && fs < 6000000) || (mode == OneWire && fs < 1000000) ||
        ((mode == Dht11 || mode == Dht22) && fs < 200000) || ((mode == Nec || mode == Sony) && fs < 30000))
        return Slow;
    if (n < 32 || !fs || (mode <= Dmx && (!baud || fs < baud * 6)))
        return Slow;
    // Ignore isolated spikes. Hysteresis is 1/4 of the measured span.
    unsigned bins[256] = {};
    for (int i = 0; i < n; i++)
        bins[raw[i]]++;
    int lo = 0, hi = 255;
    unsigned a = 0, b = 0;
    while (lo < 255 && (a += bins[lo]) < 4)
        lo++;
    while (hi > 0 && (b += bins[hi]) < 4)
        hi--;
    if (lo <= 1 || hi >= 254)
        return Clipped;
    if (hi - lo < 7)
        return Flat;
    int mid = (lo + hi) / 2, h = (hi - lo) / 8;
    bool high = raw[0] > mid;
    for (int i = 0; i < n; i++) {
        if (raw[i] > mid + h)
            high = true;
        if (raw[i] < mid - h)
            high = false;
        raw[i] = high ^ inv;
    }
    Trace t{raw, n, fs};
    if (mode == Can)
        t.can(baud, log);
    else if (mode <= Dmx)
        t.serial(mode, baud, log);
    else
        t.pulses(mode, log);
    return Good;
}
} // namespace Decode19
