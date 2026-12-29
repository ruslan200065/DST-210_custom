#include <Arduino.h>
#include <math.h>
#include "Gen.h"
#include "Config.h"
#include "Pins.h"

namespace Gen {

static const uint8_t N = 100;    // values per period, as FNIRSI
static const uint16_t LO = 124;  // about 0.1 V of 3.3
static const uint16_t HI = 3723; // about 3.0 V
static uint16_t g_tab[N];

static uint32_t timer5Clock() { // APB1 timers: twice PCLK1 when it is divided
    uint32_t ppre1 = (RCC->CFGR >> 8) & 0x7u;
    uint32_t pclk1 = (ppre1 & 0x4u) ? SystemCoreClock >> ((ppre1 & 0x3u) + 1u) : SystemCoreClock;
    return (ppre1 & 0x4u) ? pclk1 * 2u : pclk1;
}

static void fill(uint8_t wave) {
    for (uint8_t i = 0; i < N; i++) {
        float x = (float)i / N, y; // y from 0 to 1
        switch (wave) {
        case Config::GEN_SQUARE:
            y = i < N / 2 ? 1.0f : 0.0f;
            break;
        case Config::GEN_TRI:
            y = x < 0.5f ? 2.0f * x : 2.0f - 2.0f * x;
            break;
        default:
            y = 0.5f + 0.5f * sinf(6.2831853f * x);
            break;
        }
        g_tab[i] = (uint16_t)(LO + y * (HI - LO) + 0.5f);
    }
}

static void stop() {
    RCC->APB1ENR |= RCC_APB1ENR_DACEN | RCC_APB1ENR_TIM5EN;
    RCC->AHBENR |= RCC_AHBENR_DMA2EN;
    TIM5->CR1 = 0;
    DMA2_Channel3->CCR = 0;
    DAC->CR &= 0xFFFF0000u; // channel 1 off; channel 2 (the scope's threshold) left alone
}

static void drive(uint8_t w, uint32_t hz, const uint16_t* custom = nullptr) {
    RCC->APB2ENR |= RCC_APB2ENR_IOPAEN;
    stop();

    if (w == Config::GEN_OFF || w >= Config::NGEN) {
        // Held low, not left floating: with the pin floating the output stage
        // rises to about 3 V (seen on a DST-210, v0.72).
        Pins::output(PIN_A(4), false);
        return;
    }

    if (custom)
        memcpy(g_tab, custom, sizeof g_tab);
    else
        fill(w);
    Pins::mode(PIN_A(4), 0x0); // analogue: DAC1 out

    DMA2_Channel3->CPAR = (uint32_t)&DAC->DHR12R1;
    DMA2_Channel3->CMAR = (uint32_t)g_tab;
    DMA2_Channel3->CNDTR = N;
    DMA2_Channel3->CCR = DMA_CCR_MSIZE_0 | DMA_CCR_PSIZE_0 | DMA_CCR_MINC | DMA_CCR_CIRC | DMA_CCR_DIR |
                         DMA_CCR_EN; // 16 bits, memory to DAC, round

    DAC->DHR12R1 = g_tab[0];
    DAC->CR = (DAC->CR & 0xFFFF0000u) | DAC_CR_DMAEN1 | (3u << 3) | DAC_CR_TEN1 | DAC_CR_EN1; // TSEL1 = TMR5

    uint32_t ticks = (timer5Clock() + hz * 50) / (hz * N);
    uint32_t divisor = (ticks + 65535u) / 65536u;
    TIM5->PSC = divisor - 1;
    TIM5->ARR = (ticks + divisor / 2) / divisor - 1u;
    TIM5->CR2 = TIM_CR2_MMS_1; // TRGO on update
    TIM5->EGR = TIM_EGR_UG;
    TIM5->SR = 0;
    TIM5->CR1 = TIM_CR1_CEN;
}
uint32_t custom(const uint16_t* samples, uint32_t hz) {
    if (!samples || hz < 1 || hz > 10000) {
        drive(Config::GEN_OFF, 0);
        return 0;
    }
    drive(Config::GEN_SINE, hz, samples);
    uint32_t period = (TIM5->PSC + 1) * (TIM5->ARR + 1) * N;
    return (timer5Clock() + period / 2) / period;
}
void pulse(uint32_t hz) {
    drive(hz == 5 || hz == 25 || hz == 125 || hz == 625 ? Config::GEN_SQUARE : Config::GEN_OFF, hz);
}
void apply() {
    drive(Config::genOut, Config::genOut == Config::GEN_SINE50 ? 50u : 1000u);
}
void sweep(uint32_t hz) {
    drive(hz >= 50 && hz <= 8000 ? Config::GEN_SINE : Config::GEN_OFF, hz);
}

} // namespace Gen
