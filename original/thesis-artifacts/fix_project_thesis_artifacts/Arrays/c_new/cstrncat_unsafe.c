#include <stdlib.h>
#include <string.h>
extern int __VERIFIER_nondet_int(void);

extern void  __Randomizer_fill_random_cstring_nonempty(char *buf, size_t cap) ;
extern void __Randomizer_fill_random_cstring(char *buf, size_t cap);

extern int  __VERIFIER_nondet_int(void);
char *(cstrncat)(char *s1, const char *s2, int n)
 {
     char *s = s1;
     /* Loop over the data in s1.  */
     while (*s != '\0')
         s++;
     /* s now points to s1's trailing null character, now copy
        up to n bytes from s1 into s stopping if a null character
        is encountered in s2.
        It is not safe to use strncpy here since it copies EXACTLY n
        characters, NULL padding if necessary.  */
     while (n != 0 && (*s = *s2++) != '\0') {
         n--;
         s++;
     }
     if (*s != '\0')
         *s = '\0';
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
  cstrncat(s1, s2, n);
  free(s1);
  free(s2);
  return 0;
}

