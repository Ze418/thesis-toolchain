#include <stdlib.h>
#include "randomizer.h"
extern int __VERIFIER_nondet_int(void);
void diff(int *A, int Alen, int *B, int Blen, int *D)
{
    int k = 0;
    int i = 0;
    int l1 = Alen;
    int l2 = Blen;
    int found;

    while (i < l1) {
        int j = 0;
        found = 0;
        while (j < l2 && !found) {
            if(A[i] == B[j]) {
                found = 1;
            } else {
                j++;
            }
        }
        if (!found) {
            D[k] = A[i];
            k++;
        }
        i++;
    }
}

int main() {
  int *A = NULL;
  int Alen = __VERIFIER_nondet_int();
  int *B =NULL;
  int Blen = __VERIFIER_nondet_int();
  int *D=NULL;
  A = (int *)malloc((size_t)Alen * sizeof *A);
  D = (int *)malloc((size_t)Alen * sizeof *D);
  if (!A || !D) { free(A); free(D); return 0; }
  for (int i = 0; i < Alen; ++i) {
            A[i] = __Randomizer_nondet_int_range0();  
        }
  if (Blen > 0) {
        B = (int *)malloc((size_t)Blen * sizeof *B);
        if (!B) { free(A); free(D); return 0; }
        for (int j = 0; j < Blen; ++j) {
            B[j] = __Randomizer_nondet_int_range0();
        }
    }
  diff(A, Alen, B, Blen, D);
  free(A);
  free(B);
  free(D);
  return 0;
}
