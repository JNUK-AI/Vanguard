struct __attribute__((capability("mutex"))) Mutex {
    void lock() __attribute__((acquire_capability())) {}
    void unlock() __attribute__((release_capability())) {}
};
struct __attribute__((scoped_lockable)) Guard {
    Mutex& m;
    explicit Guard(Mutex& lock) __attribute__((acquire_capability(lock))) : m(lock) { m.lock(); }
    ~Guard() __attribute__((release_capability())) { m.unlock(); }
};
struct Counter {
    Mutex mu;
    int value __attribute__((guarded_by(mu))) = 0;
    void bumpLocked() {
        Guard g(mu);
        value = 1;
    }
};
