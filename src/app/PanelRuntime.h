#pragma once
#include "Applications.h"
// Own the lifetime of the PC overlay, independently of the active measuring app.
// Hardware hooks are supplied by the device or the native regression fixture.
struct PanelRuntime {
    bool local = false, forwardRun = false;
    void reset(Lcd& tft) {
        tft.pcMute = false;
        PC22::buffer().reset();
        PC22::token() = 0;
        local = forwardRun = armed = pressed = false;
        ticket = painted = 0;
        since = millis();
    }
    bool poll(Lcd& tft, uint8_t app, void (*redrawAll)()) {
        forwardRun = false;
        auto& screen = PC22::buffer();
        if (!Link::fast())
            local = false;
        if (!Applications::supported(app))
            return false;
        if (Link::fast() && millis() - last >= 250 && Link::room() > 600) {
            last = millis();
            if (app == APP_GENERATOR)
                Lab::reportPC();
            if (app == APP_CAPSTEP || app == APP_RCTEST)
                Transient::reportPC();
            if (app == APP_POWER || app == APP_FAULTS || app == APP_EVENTS)
                Diagnostics::reportPC();
        }
        bool hazard = false;
#ifdef DMM_APP
        hazard = (app == APP_DMM || app == APP_LOG || app == APP_POWER || app == APP_FAULTS ||
                  app == APP_EVENTS) &&
                 Dmm::hazard();
#endif
        if (!hazard)
            pollKey(app, screen);
        if ((screen.ready || screen.visible) &&
            (hazard || Keys::physical(Keys::MODE) || Keys::physical(Keys::RUN))) {
            forwardRun = Keys::physical(Keys::RUN) &&
                         (app == APP_SCOPE || (app == APP_GENERATOR && Lab::active()) ||
                          ((app == APP_CAPSTEP || app == APP_RCTEST) && Transient::measuring()) ||
                          ((app == APP_FAULTS || app == APP_EVENTS) && Diagnostics::recording()));
            local = true;
            screen.ready = false;
            screen.last = millis() - 4000;
            Link::send("{\"t\":\"panellocal\"}");
            Keys::sync();
        }
        if (app != APP_SCOPE) {
            bool restore = false;
            bool excite = (app == APP_CAPSTEP || app == APP_RCTEST) && Transient::measuring();
            PC22::paintDesktop(tft, restore, !local && !hazard && !excite,
                               Lab::active() ? "RusXray   /   PC       OUT ON           USB"
                                             : "RusXray   /   PC                        USB");
            if (restore) {
                tft.setTextWrap(false);
                if (app == APP_TESTER)
                    redrawAll();
                if (app == APP_LOG)
                    Logger::restorePC(tft);
#ifdef DMM_APP
                if (app == APP_DMM)
                    MeterView::restorePC(tft);
#endif
                if (app == APP_GENERATOR || app == APP_FFT)
                    Lab::restorePC(tft);
                if (app == APP_CAPSTEP || app == APP_RCTEST)
                    Transient::restorePC(tft);
                if (app == APP_POWER || app == APP_FAULTS || app == APP_EVENTS)
                    Diagnostics::restorePC(tft);
                if (app == APP_CAN || app == APP_DECODE)
                    Bus19::restorePC(tft);
                tft.rxDirty = true;
                Keys::sync();
            }
        }
        return screen.visible && !local && Link::fast() && millis() - screen.last <= 3000;
    }

  private:
    uint32_t last = 0, since = 0;
    bool armed = false, pressed = false;
    int ticket = 0, painted = 0;
    void pollKey(uint8_t app, const Screen20::Frame& screen) {
        // Only the physical switch can confirm a displayed step. Ignore injected USB keys.
        if (painted != PC22::token()) {
            armed = pressed = false;
            painted = PC22::token();
            since = millis();
        }
        if (!screen.visible || !Link::fast() || millis() - screen.last > 3000) {
            armed = pressed = false;
            since = millis();
        } else {
            bool ok = Keys::physical(Keys::OK);
            if (!ok) {
                if (pressed && millis() - since >= 40 && millis() - since < 700 && ticket &&
                    ticket == PC22::token()) {
                    char b[80];
                    snprintf(b, sizeof b, "{\"t\":\"panelkey\",\"k\":%d,\"a\":%d}", ticket, app);
                    Link::send(b);
                }
                if (pressed)
                    since = millis();
                pressed = false;
                armed = millis() - since > 100;
            } else if (armed && !pressed) {
                pressed = true;
                since = millis();
                ticket = PC22::token();
            }
        }
    }
};
