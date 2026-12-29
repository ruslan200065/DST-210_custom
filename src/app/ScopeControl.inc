// Compiled in Scope and in the host-side protocol fixture.
static bool control18(const char* line) {
    auto value = [&](const char* k, int fallback) { return Link::fieldNum(line, k, fallback); };
    int op = value("op", 0);
    if (op < 0 || op > 5 || (rxPull && op))
        return false;
    if (op == 5) {
        int tb = value("tb", -1), r = value("r", -1), dc = value("dc", -1), fall = value("fall", -1);
        int level = value("level", -1), manual = value("man", -1), norm = value("norm", -1);
        int trail = value("trail", -1), ca = value("a", -1), cb = value("b", -1), cur = value("cur", -1);
        if (tb < 0 || tb >= NTB || r < 0 || r > Frontend::RANGE_MAX || level < 0 || level > 255 || dc < 0 ||
            dc > 1 || fall < 0 || fall > 1 || manual < 0 || manual > 1 || norm < 0 || norm > 1 || trail < 0 ||
            trail > 3 || ca < 0 || ca >= PW || cb < 0 || cb >= PW || cur < 0 || cur > 1)
            return false;
        EXTI->IMR &= ~1u;
        TIM7->CR1 = 0;
        stopConverter();
        g_tb = tb;
        g_dc = dc;
        g_falling = fall;
        normal18 = norm;
        manual18 = manual;
        Frontend::setRange(r);
        Frontend::setCouplingDC(dc);
        setLevel(level);
        depth = trail;
        cursorX[0] = ca;
        cursorX[1] = cb;
        cursors = cur;
    }
    if (op == 2 && g_state != STOPPED) {
        EXTI->IMR &= ~1u;
        TIM7->CR1 = 0;
        stopConverter();
        g_ap = A_OFF;
        take(g_done);
        g_state = STOPPED;
        showStopped();
        offer();
        refresh18 = true;
    } else if (op && op != 2) {
        EXTI->IMR &= ~1u;
        TIM7->CR1 = 0;
        stopConverter();
        g_ap = A_OFF;
        g_trust = 0;
        g_zoom = 1;
        g_pos = 0;
        g_have = g_fresh = false;
        if (op == 4) {
            normal18 = manual18 = false;
            g_autoOld = g_tb;
            g_tb = TB_AUTO;
            g_ap = A_RANGE;
            g_autoSteps = 12;
            g_autoNone = false;
        }
        frames = 0;
        g_barOn = g_lineOn = g_footOn = false;
        retime();
        if (op == 3)
            armSingle();
        else
            armRun();
        refresh18 = true;
    }
    char msg[256];
    snprintf(
        msg, sizeof msg,
        "{\"t\":\"ctl\",\"id\":%ld,\"tb\":%d,\"r\":%d,\"dc\":%d,\"fall\":%d,\"level\":%d,\"man\":%d,\"norm\":%d,\"trail\":%d,\"a\":%d,\"b\":%d,\"cur\":%d,\"run\":\"%s\",\"zero\":%d,\"cpv\":%d,\"out\":%d,\"tuning\":%d}",
        (long)value("id", 0), g_tb, Frontend::range(), g_dc, g_falling, g_level, manual18, normal18, depth,
        cursorX[0], cursorX[1], cursors, runState(), Frontend::zeroCounts(), Frontend::countsPerVolt(),
        Lab::frequency(), g_ap != A_OFF);
    Link::send(msg);
    return true;
}
