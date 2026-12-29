// Compiled in Scope and in the host-side protocol fixture.
static void packet(uint16_t start, uint16_t count, bool full) {
    // All fields little-endian. CRC covers the header after magic and the samples.
    uint8_t* b = (uint8_t*)g_out;
    unsigned pos = 0;
    auto u16 = [&](uint16_t x) {
        b[pos++] = x;
        b[pos++] = x >> 8;
    };
    auto u32 = [&](uint32_t x) {
        u16(x);
        u16(x >> 16);
    };
    u32(0x37585200);
    u16(count);
    u16((full ? 1 : 0) | (g_dc ? 2 : 0));
    u32(rxSeq++);
    u32(g_rate);
    u32(uint32_t(Frontend::countsPerVolt()) * 1000 / 16);
    u32(millis());
    u16((Frontend::zeroCounts() + 8) / 16);
    u16(Lab::frequency());
    u16(g_capId);
    u16(start);
    u16(g_len);
    u16(Frontend::range());
    for (unsigned j = 0; j < count; j++)
        b[pos++] = at(start + j);
    static const uint32_t table[] = {0,          0x1db71064, 0x3b6e20c8, 0x26d930ac, 0x76dc4190, 0x6b6b51f4,
                                     0x4db26158, 0x5005713c, 0xedb88320, 0xf00f9344, 0xd6d6a3e8, 0xcb61b38c,
                                     0x9b64c2b0, 0x86d3d2d4, 0xa00ae278, 0xbdbdf21c};
    uint32_t c = ~0u;
    for (unsigned i = 4; i < pos; i++) {
        c ^= b[i];
        c = (c >> 4) ^ table[c & 15];
        c = (c >> 4) ^ table[c & 15];
    }
    u32(~c);
    Link::block(b, pos);
}
