// From dst210-link (src/hw/Lcd.h); the DSO-510 V2.0.5 start-up (0x080295xx)
// has the same bus timing, PD6 reset and ST7789 sequence. Only MADCTL differs
// (Lcd.cpp).
// The DST-210 screen: an ST7789 on the XMC (the AT32's FSMC), 16-bit bus,
// 320x240 landscape, RGB565, one bus write per pixel. Everything here is taken
// from the FNIRSI start-up (its 0x0801F0B0): pins, bus timing, reset
// pulse on PD6 and the controller's register sequence.
#pragma once
#include <Adafruit_GFX.h>

class Lcd : public Adafruit_GFX {
  public:
    static uint8_t glyph(uint8_t c, int row) {
        static const uint8_t ru[32][7] = {
            {14, 17, 17, 31, 17, 17, 17}, {31, 16, 16, 30, 17, 17, 30}, {30, 17, 17, 30, 17, 17, 30},
            {31, 16, 16, 16, 16, 16, 16}, {6, 10, 10, 10, 10, 31, 17},  {31, 16, 16, 30, 16, 16, 31},
            {21, 21, 21, 14, 21, 21, 21}, {14, 17, 1, 6, 1, 17, 14},    {17, 17, 19, 21, 25, 17, 17},
            {10, 4, 17, 19, 21, 25, 17},  {17, 18, 20, 24, 20, 18, 17}, {7, 9, 9, 9, 9, 9, 17},
            {17, 27, 21, 21, 17, 17, 17}, {17, 17, 17, 31, 17, 17, 17}, {14, 17, 17, 17, 17, 17, 14},
            {31, 17, 17, 17, 17, 17, 17}, {30, 17, 17, 30, 16, 16, 16}, {15, 16, 16, 16, 16, 16, 15},
            {31, 4, 4, 4, 4, 4, 4},       {17, 17, 17, 15, 1, 1, 14},   {4, 14, 21, 21, 21, 14, 4},
            {17, 17, 10, 4, 10, 17, 17},  {18, 18, 18, 18, 18, 31, 1},  {17, 17, 17, 15, 1, 1, 1},
            {21, 21, 21, 21, 21, 21, 31}, {21, 21, 21, 21, 21, 31, 1},  {24, 16, 8, 14, 9, 9, 14},
            {17, 17, 17, 29, 21, 21, 29}, {16, 16, 16, 30, 17, 17, 30}, {14, 17, 1, 7, 1, 17, 14},
            {18, 21, 21, 29, 21, 21, 18}, {15, 17, 17, 15, 5, 9, 17}};
        return (c >= 192 && c <= 223 && row >= 0 && row < 7) ? ru[c - 192][row] : 0;
    }
    using Adafruit_GFX::write;
    size_t write(uint8_t c) override {
        // Russian capitals, single byte per display cell.
        if (c < 192 || c > 223 || gfxFont)
            return Adafruit_GFX::write(c);
        if (wrap && cursor_x + 6 * textsize_x > _width) {
            cursor_x = 0;
            cursor_y += 8 * textsize_y;
        }
        if (textbgcolor != textcolor)
            fillRect(cursor_x, cursor_y, 6 * textsize_x, 8 * textsize_y, textbgcolor);
        for (int y = 0; y < 7; ++y)
            for (int x = 0; x < 5; ++x)
                if (glyph(c, y) & (16 >> x))
                    fillRect(cursor_x + x * textsize_x, cursor_y + y * textsize_y, textsize_x, textsize_y,
                             textcolor);
        cursor_x += 6 * textsize_x;
        return 1;
    }
    void rxTitle(const char*, int width);
    bool rxDirty = true, pcMute = false;
    void rxBar(const char*, bool, bool);
    Lcd() : Adafruit_GFX(320, 240) {}
    // `stage`, when given, is called with 2..10 as begin() goes, for a probe
    // to report how far it got (or to stop there).
    void begin(void (*stage)(uint32_t) = nullptr);
    // RDDID (0x04): 0x858552 on an ST7789V.
    uint32_t readId();
    // Backlight: 1 kHz PWM on PA2 (TMR9 channel 1), as FNIRSI sets it up;
    // `percent` 0..100 is the compare value against a period of 100.
    void backlight(uint8_t percent);
    // A row of what is on the screen, as RGB565, read out of the controller's
    // own memory (RAMRD): for a picture of the screen sent to the page.
    static void readRow(int16_t y, uint16_t* out);
    void drawPixel(int16_t x, int16_t y, uint16_t c) override;
    void fillRect(int16_t x, int16_t y, int16_t w, int16_t h, uint16_t c) override;
    void drawFastHLine(int16_t x, int16_t y, int16_t w, uint16_t c) override { fillRect(x, y, w, 1, c); }
    void drawFastVLine(int16_t x, int16_t y, int16_t h, uint16_t c) override { fillRect(x, y, 1, h, c); }
    void fillScreen(uint16_t c) override { fillRect(0, 0, 320, 240, c); }
    // h pixels down from (x, y), one column, as they are given (a game's frame
    // drawn column by column, each column whole: no flicker).
    void pushColumn(int16_t x, int16_t y, int16_t h, const uint16_t* px);

  private:
    void window(uint16_t x0, uint16_t y0, uint16_t x1, uint16_t y1);
};
