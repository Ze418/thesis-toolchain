#include <stdlib.h>
#include <string.h>
extern int __VERIFIER_nondet_int(void);

extern void  __Randomizer_fill_random_cstring_nonempty(char *buf, size_t cap) ;
extern void __Randomizer_fill_random_cstring(char *buf, size_t cap);

char *(cstrncpy)(char *s1, const char *s2, int n)
 {
     char *dst = s1;
     const char *src = s2;
     char *us;
     int n2;
     /* Copy bytes, one at a time.  */
     while (n > 0) {
         n--;
         if ((*dst++ = *src++) == '\0') {
             /* If we get here, we found a null character at the end
                of s2, so use memset to put null bytes at the end of
                s1.  */
             us = dst;
             n2 = n;
             while (n2-- != 0)
                 *us++ = '\0';
             break;
         }
     }
     return s1;
 }

int main() {
  size_t cap1 = 128, cap2 = 64;
  char *s1 = malloc(cap1);
  char *s2 = malloc(cap2);
  if (!s1 || !s2) return 0;
  __Randomizer_fill_random_cstring_nonempty(s2, 128);
  __Randomizer_fill_random_cstring(s1, 64);
  int n = __VERIFIER_nondet_int();
  cstrncpy(s1, s2, n);
  free(s1);
  free(s2);
  return 0;
}
