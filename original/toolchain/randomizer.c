// nondet_deterministic.c
// Deterministic replacement for SV-COMP nondet functions.
// Compile and link this file with your benchmark.

#include "randomizer.h"
static uint64_t pcg_state = 0x853c49e6748fea9bULL;
static uint64_t pcg_inc   = 0xda3e39cb94b95bdbULL; // must be odd

static inline uint32_t pcg32_next(void) {
    uint64_t old = pcg_state;
    pcg_state = old * 6364136223846793005ULL + (pcg_inc | 1ULL);
    uint32_t xorshifted = (uint32_t)(((old >> 18u) ^ old) >> 27u);
    uint32_t rot = (uint32_t)(old >> 59u);
    return (xorshifted >> rot) | (xorshifted << ((-(int32_t)rot) & 31));
}

static void nondet_set_seed_u64(uint64_t seed, uint64_t seq) {
    pcg_state = 0U;
    pcg_inc   = (seq << 1u) | 1u;
    (void)pcg32_next();
    pcg_state += seed;
    (void)pcg32_next();
}

/* Parse NONDET_SEED env var if present, else use a fixed default. */
static void nondet_init_seed(void) {
    const char *s = getenv("NONDET_SEED");
    if (!s || !*s) {
        // Fixed default → identical outputs across runs unless overridden
        nondet_set_seed_u64(0x4d595df4d0f33173ULL, 0x14057b7ef767814fULL);
        return;
    }
    // Accept decimal or 0x... hex
    errno = 0;
    char *end = NULL;
    unsigned long long val = strtoull(s, &end, 0);
    if (errno == 0 && end && *end == '\0') {
        nondet_set_seed_u64((uint64_t)val, 0xda3e39cb94b95bdbULL);
    } else {
        // Fallback if parse fails
        nondet_set_seed_u64(0x4d595df4d0f33173ULL, 0x14057b7ef767814fULL);
    }
}
/* internal helper can be static inline (file-local) */
static inline int32_t rnd_i32_inclusive(int32_t lo, int32_t hi) {
    if (lo > hi) { int32_t t = lo; lo = hi; hi = t; }
    uint64_t span = (uint64_t)((int64_t)hi - (int64_t)lo) + 1u;
    if (span >= (1ull<<32)) return lo + (int32_t)pcg32_next();
    uint32_t bound = (uint32_t)span;
    uint32_t threshold = (uint32_t)(-bound) % bound;
    uint32_t r; do { r = pcg32_next(); } while (r < threshold);
    return lo + (int32_t)(r % bound);
}


#if defined(__GNUC__) || defined(__clang__)
__attribute__((constructor))
#endif
#define __RND_GET_MACRO(_1,_2,NAME,...) NAME
#define __Randomizer_nondet_int_range(...) \
  __RND_GET_MACRO(__VA_ARGS__, \
                  __Randomizer_nondet_int_range2, \
                  __Randomizer_nondet_int_range1, \
                  __Randomizer_nondet_int_range0)(__VA_ARGS__)

static void nondet_ctor(void) { nondet_init_seed(); }






int32_t __Randomizer_nondet_int_range0(void)                  { return (int32_t)pcg32_next(); }
int32_t __Randomizer_nondet_int_range1(int32_t hi)            { return rnd_i32_inclusive(0, hi); }
int32_t __Randomizer_nondet_int_range2(int32_t lo,int32_t hi) { return rnd_i32_inclusive(lo, hi); }



// Fill buffer with printable non-NUL ASCII and NUL-terminate (safe C-string)
void __Randomizer_fill_random_cstring(char *buf, size_t cap) {
    if (!buf || cap == 0) return;
    size_t len = 0;
    if (cap > 1) {
        len = (size_t) __Randomizer_nondet_int_range2(0, (int)cap - 1);
    }
    if (len > cap - 1) len = cap - 1;
    for (size_t i = 0; i < len; ++i) {
        buf[i] = (char)(33 + (pcg32_next() % 94)); // ASCII 33..126
    }
    buf[len] = '\0';
}

void  __Randomizer_fill_random_cstring_nonempty(char *buf, size_t cap) {
    if (!buf || cap == 0) return;
    if (cap == 1) { buf[0] = '\0'; return; }

    size_t len = (size_t) __Randomizer_nondet_int_range2(1, (int)cap - 1);
    for (size_t i = 0; i < len; ++i)
        buf[i] = (char)(33 +  __Randomizer_nondet_int_range2(0, 93)); // 33..126
    buf[len] = '\0';
}