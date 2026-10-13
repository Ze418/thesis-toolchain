#ifndef RANDOMIZER_H
#define RANDOMIZER_H

#include <stdint.h>
#include <stddef.h>
#include <stdlib.h>
#include <string.h>
#include <errno.h>

#ifdef __cplusplus
extern "C" {
#endif
extern void  __Randomizer_fill_random_cstring_nonempty(char *buf, size_t cap);
extern void __Randomizer_fill_random_cstring(char *buf, size_t cap);
extern void __Randomizer_fill_random_bytes(void *buf, size_t n);

extern int32_t __Randomizer_nondet_int_range0(void);
extern int32_t __Randomizer_nondet_int_range1(int32_t hi);
extern int32_t __Randomizer_nondet_int_range2(int32_t lo, int32_t hi);
/* Macro "overload" that dispatches to the right helper */
#define __RND_GET_MACRO(_1,_2,NAME,...) NAME
#define __Randomizer_nondet_int_range(...) \
  __RND_GET_MACRO(__VA_ARGS__, \
                  __Randomizer_nondet_int_range2, \
                  __Randomizer_nondet_int_range1, \
                  __Randomizer_nondet_int_range0)(__VA_ARGS__)
#define __Randomizer_nondet_long_range(...) \
  __RND_GET_MACRO(__VA_ARGS__, \
                  __Randomizer_nondet_long_range2, \
                  __Randomizer_nondet_long_range1, \
                  __Randomizer_nondet_long_range0)(__VA_ARGS__)

#ifdef __cplusplus
}
#endif
#endif 