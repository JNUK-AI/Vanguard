enum class Mode : unsigned char { Invalid = 0, Fast = 1, Safe = 2 };
bool acceptMode(const Mode mode) {
    if ((mode == Mode::Invalid) || (mode > Mode::Safe)) {
        return false;
    }
    return true;
}
