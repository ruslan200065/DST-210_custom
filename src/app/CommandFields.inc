// Included inside namespace Link in firmware and native tests.
// The value after "key": in a flat JSON object.
static const char* find(const char* line, const char* key) {
    char pat[24];
    snprintf(pat, sizeof(pat), "\"%s\":", key);
    const char* v = strstr(line, pat);
    if (!v)
        return nullptr;
    v += strlen(pat);
    while (*v == ' ')
        v++;
    return v;
}

bool field(const char* line, const char* key, char* out, uint8_t size) {
    const char* v = find(line, key);
    if (!v || *v != '"')
        return false;
    uint8_t k = 0;
    for (v++; *v && *v != '"' && k + 1 < size; v++)
        out[k++] = *v;
    out[k] = 0;
    return true;
}

int32_t fieldNum(const char* line, const char* key, int32_t missing) {
    const char* v = find(line, key);
    return v && (*v == '-' || (*v >= '0' && *v <= '9')) ? (int32_t)strtol(v, nullptr, 10) : missing;
}
