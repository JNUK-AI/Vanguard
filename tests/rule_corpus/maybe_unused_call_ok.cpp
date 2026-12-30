bool revokeSlot();
bool step([[maybe_unused]] int hint) {
    [[maybe_unused]] const int constant = 4;
    const bool ok = revokeSlot();
    return ok;
}
