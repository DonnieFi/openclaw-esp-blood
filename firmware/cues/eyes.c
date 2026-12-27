// Blue Eyes signature v1: RGB0, RGB1, duration_ms. Invalid inputs return off.
int eyes_cue(int step, int field) {
    if (step < 0) return 0;
    if (step > 5) return 0;
    if (field < 0) return 0;
    if (field > 2) return 0;
    if (field == 2) return step < 2 ? 1500 : 1250;
    if (step == 0) return 6291456;
    if (step == 1) return 96;
    if (step == 2) return field == 0 ? 6298112 : 12288;
    if (step == 4) return field == 0 ? 6298112 : 12288;
    return field == 0 ? 12288 : 6298112;
}
