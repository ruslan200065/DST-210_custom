#include "Keys.h"
#include "Theme.h"
#include "Lcd.h"
namespace RX {
using namespace Keys;
struct Cmd {
    const char* title;
    int8_t minus, plus, action;
};
constexpr int NONE = -1, HOLD_AUTO = 20, HOLD_MODE = 21;
static const Cmd meter[] = {
    {"\302\310\304", LEFT, RIGHT, RIGHT},         {"\335\322\300\313\316\315", NONE, NONE, UP},
    {"\304\316\317\323\321\312", 31, DOWN, DOWN}, {"AC/DC", NONE, NONE, OK},
    {"\321\301\320\316\321", NONE, NONE, AUTO},   {"\306\323\320\315\300\313", NONE, NONE, MODE}};
static const Cmd scope[] = {{"\302\320\305\314\337 / \321\304\302\310\303", LEFT, RIGHT, NONE},
                            {"\330\312\300\313\300 / \307\323\314", DOWN, UP, NONE},
                            {"\316\304\310\315 \312\300\304\320", NONE, NONE, OK},
                            {"\300\302\322\316\330\312\300\313\300", NONE, NONE, AUTO},
                            {"\324\320\316\315\322", NONE, NONE, HOLD_AUTO},
                            {"AC/DC", NONE, NONE, RELEARN},
                            {"\312\323\320\321\316\320 A", 41, 42, 43},
                            {"\312\323\320\321\316\320 B", 44, 45, 43},
                            {"\330\300\303 \312\323\320\321\316\320\300", 46, 47, 47},
                            {"\317\316\321\313\305\321\302\305\327\305\315\310\305", 48, 49, 49},
                            {"OUT \303\326 / \321\322\316\317", 51, 52, 53}};
static const Cmd logger[] = {{"\303\320\300\324\310\312", UP, DOWN, DOWN},
                             {"\307\300\317\310\321\334 / \316\301\307\316\320", AUTO, AUTO, AUTO}};
static const Cmd signalCmd[] = {{"\302\310\304", 31, MODE, MODE},
                                {"\320\300\307\301\316\320", NONE, NONE, AUTO},
                                {"\322\305\321\322\305\320", NONE, NONE, OK},
                                {"\313\310\315\310\337", NONE, NONE, DOWN},
                                {"\304\305\314\316 / \301\300\311\322", LEFT, RIGHT, NONE},
                                {"\324\310\312\321 / \317\316\310\321\312", NONE, NONE, 61},
                                {"\300\315\300\313\310\307", NONE, NONE, 62}};
static const Cmd tester[] = {
    {"\335\312\320\300\315", 31, MODE, MODE},
    {"115200 TTL", NONE, NONE, 54},
    {"9600 TTL", NONE, NONE, 30},
    {"\301\316\304 / TTL", 55, 56, 54},
    {"\330\312\300\313\300 / \301\300\311\322", LEFT, RIGHT, NONE},
    {"\327\300\321\322\316\322\300 / \317\316\320\316\303", DOWN, UP, NONE},
    {"\321\312\316\320\316\321\322\334", NONE, NONE, AUTO},
    {"RS232 / TTL", NONE, NONE, OK},
    {"\317\316\310\321\312", NONE, NONE, RELEARN},
    {"\300\302\322\316\317\316\320\316\303", NONE, NONE, HOLD_AUTO},
    {"\304\305\314\316 \302 \316\306\310\304\300\315\310\310", NONE, NONE, HOLD_MODE}};
static const Cmd dc[] = {{"\313\310\315\310\337", LEFT, RIGHT, NONE},
                         {"\304\316\317\323\321\312", DOWN, UP, NONE},
                         {"\321\301\320\316\321", NONE, NONE, AUTO}};
static const Cmd capacitance[] = {{"\320\305\307\310\321\322\316\320", LEFT, RIGHT, NONE},
                                  {"\321\325\305\314\300 / \310\322\316\303", NONE, NONE, OK},
                                  {"\321\301\320\316\321", NONE, NONE, AUTO}};
static const Cmd unknownRC[] = {{"\321\325\305\314\300 / \310\322\316\303", NONE, NONE, OK},
                                {"\321\301\320\316\321", NONE, NONE, AUTO}};
static const Cmd response[] = {{"\322\316\327\312\300", LEFT, RIGHT, NONE},
                               {"\321\301\320\316\321 \335\322\300\313\316\315\300", NONE, NONE, OK}};
static const Cmd watch[] = {{"\312\320\323\303", NONE, NONE, OK}, {"\321\301\320\316\321", NONE, NONE, AUTO}};
static int pos = 0;
int selection() {
    return pos;
}
static const Cmd generator[] = {{"\324\316\320\314\300", LEFT, RIGHT, RIGHT},
                                {"\327\300\321\322\316\322\300 / \330\300\303", LEFT, RIGHT, OK},
                                {"\320\300\307\314\300\325", LEFT, RIGHT, OK},
                                {"\326\305\315\322\320", LEFT, RIGHT, OK},
                                {"\307\300\317\316\313\315\305\315\310\305", LEFT, RIGHT, OK},
                                {"\320\300\307\302\305\320\322\312\300", LEFT, RIGHT, RIGHT},
                                {"\324\316\315 \302 \314\305\315\336", LEFT, RIGHT, OK}};
static const Cmd spectrum[] = {{"\317\316\313\316\321\300", LEFT, RIGHT, RIGHT},
                               {"\304\310\300\317\300\307\316\315", LEFT, RIGHT, OK},
                               {"\314\300\312\321\310\314\323\314", LEFT, RIGHT, OK},
                               {"\302\325\316\304 AC/DC", LEFT, RIGHT, RIGHT},
                               {"OUT \303\326 / \321\322\316\317", 51, 52, 53},
                               {"\335\322\300\313\316\315 A / \321\301\320\316\321", NONE, NONE, 57}};
static const Cmd powerCmd[] = {
    {"\315\316\314\310\315\300\313", LEFT, RIGHT, OK},         {"\304\316\317\323\321\312", LEFT, RIGHT, OK},
    {"\317\323\313\334\321\300\326\310\310", LEFT, RIGHT, OK}, {"\317\316\313\316\321\300", LEFT, RIGHT, OK},
    {"\304\310\300\317\300\307\316\315", LEFT, RIGHT, OK},     {"\321\301\320\316\321", NONE, NONE, OK}};
static const Cmd faults[] = {{"\321\316\301\333\322\310\305", LEFT, RIGHT, OK},
                             {"\320\305\306\310\314", LEFT, RIGHT, OK},
                             {"\315\316\314\310\315\300\313", LEFT, RIGHT, OK},
                             {"\304\316\317\323\321\312 V", LEFT, RIGHT, OK},
                             {"\304\316\317\323\321\312 \330\310\314", LEFT, RIGHT, OK},
                             {"\304\310\300\317\300\307\316\315", LEFT, RIGHT, OK},
                             {"\316\327\310\321\322\310\322\334", NONE, NONE, OK}};
static const Cmd decode19[] = {{"\317\320\316\322\316\312\316\313", LEFT, RIGHT, OK},
                               {"\321\312\316\320\316\321\322\334", LEFT, RIGHT, OK},
                               {"\317\316\313\337\320\315\316\321\322\334", LEFT, RIGHT, OK},
                               {"\304\310\300\317\300\307\316\315", LEFT, RIGHT, OK},
                               {"\312\300\304\320", LEFT, RIGHT, OK},
                               {"\316\327\310\321\322\310\322\334", NONE, NONE, OK}};
static bool help = false;
static uint8_t owner = 255;
static const Cmd* list;
static int count;
template <int N> static void use(const Cmd (&a)[N]) {
    list = a;
    count = N;
}
static void post(int k) {
    if (k == HOLD_AUTO)
        route(AUTO, LONG);
    else if (k == HOLD_MODE)
        route(MODE, LONG);
    else
        route(k, SHORT);
}
static uint8_t lastTheme;
static bool dirty = true;
static void init(uint8_t a) {
    owner = a;
    pos = 0;
    help = false;
    dirty = true;
    list = nullptr;
    count = 0;
    switch (a) {
    case 32:
    case 33:
        use(decode19);
        break;
    case 1:
        use(tester);
        break;
    case 5:
        use(signalCmd);
        break;
    case 6:
        use(logger);
        break;
    case 8:
        use(meter);
        break;
    case 9:
        use(scope);
        break;
    case 14:
        use(dc);
        break;
    case 20:
        use(watch);
        break;
    case 21:
        use(response);
        break;
    case 28:
        use(powerCmd);
        break;
    case 29:
    case 31:
        use(faults);
        break;
    case 24:
        use(generator);
        break;
    case 25:
        use(spectrum);
        break;
    case 22:
        use(capacitance);
        break;
    case 23:
        use(unknownRC);
        break;
    }
}
bool begin(uint8_t a) {
    route(-1, 0);
    if (a != owner)
        init(a);
    if (!a)
        return false;
    bool home = hit(MODE);
    uint8_t confirm = press(OK);
    bool u = hit(UP), d = hit(DOWN), l = hit(LEFT), r = hit(RIGHT), play = hit(RUN);
    if (hit(AUTO)) {
        help = !help;
        dirty = true;
    }
    if (home || confirm == LONG) {
        if (a != 4)
            return true;
        post(MODE);
        return false;
    }
    int k = NONE;
    if (list) {
        if (u || d) {
            pos = (pos + count + int(d) - int(u)) % count;
            dirty = true;
            help = false;
        }
        auto& item = list[pos];
        if (l)
            k = item.minus;
        if (r)
            k = item.plus;
        if (confirm == SHORT)
            k = item.action;
        if (play && a != 14)
            k = RUN;
    } else if (a == 4) {
        k = u ? UP : d ? DOWN : l ? LEFT : r ? RIGHT : confirm == SHORT ? OK : NONE;
    } else {
        k = u ? LEFT : d ? RIGHT : l ? DOWN : r ? UP : confirm == SHORT ? OK : NONE;
    }
    post(k);
    return false;
}
void finish(Lcd& t, uint8_t a) {
    route(-1, 0);
    if (a != owner)
        init(a);
    if (!a)
        return;
    if (!dirty && !t.rxDirty && lastTheme == Theme::idx)
        return;
    lastTheme = Theme::idx;
    dirty = false;
    char label[54];
    if (help)
        snprintf(
            label, sizeof(label),
            "\036\037 \302\333\301\316\320  <> \317\320\300\302\312\300  OK \302\302\316\304  MODE \314\305\315\336");
    else if (list) {
        auto& v = list[pos];
        snprintf(label, sizeof(label), "%d/%d %s %s", pos + 1, count, v.title,
                 v.action != NONE ? (v.plus != NONE ? "<> OK" : "OK") : "<>");
    } else
        snprintf(label, sizeof(label), "%s",
                 a == 4    ? "\317\323\315\312\322 <>  OK \321\316\325\320\300\315\310\322\334"
                 : a == 10 ? "\317\316\313\316\321\300 <>  OK \304\300\313\305\305"
                 : a == 11 ? "\317\316\313\305 <>  OK \330\300\303 / \320\305\306\310\314"
                           : "\317\316\313\305 <>  OK \330\300\303");
    t.rxBar(label, help,
            a == 32 || a == 33 || a == 28 || a == 29 || a == 31 || a == 24 || a == 25 || a == 22 || a == 23 ||
                a == 21 || a == 20 || a == 1 || a == 5 || a == 6 || a == 8 || a == 9);
}
} // namespace RX
