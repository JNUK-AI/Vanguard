struct __attribute__((capability("mutex"))) Mutex {
    void lock() __attribute__((acquire_capability())) {}
    void unlock() __attribute__((release_capability())) {}
};
struct Counter {
    Mutex mu;
    int value __attribute__((guarded_by(mu))) = 0;
    void bumpUnlocked() {
        value = 1;
    }
};
