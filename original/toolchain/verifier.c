#include <stdio.h>
#include <stdlib.h>

static FILE *input_file = NULL;

void init_input() {
    if (!input_file) {
        input_file = fopen("input.txt", "r");
        if (!input_file) {
            fprintf(stderr, "Error: Could not open input.txt\n");
            exit(1);
        }
    }
}

int __VERIFIER_nondet_int() {
    init_input();
    int val;
    if (fscanf(input_file, "%d", &val) != 1) {
        fprintf(stderr, "Error: Not enough input values in input.txt\n");
        exit(1);
    }
    return val;
}
__u_long __VERIFIER_nondet_ulong() {
    init_input();
    __u_long val;
    if (fscanf(input_file, "%ld", &val) != 1) {
        fprintf(stderr, "Error: Not enough input values in input.txt\n");
        exit(1);
    }
    return val;
}
long __VERIFIER_nondet_long() {
    init_input();
    long val;
    if (fscanf(input_file, "%ld", &val) != 1) {
        fprintf(stderr, "Error: Not enough input values in input.txt\n");
        exit(1);
    }
    return val;
}
__u_int __VERIFIER_nondet_uint() {
    init_input();
    __u_long val;
    if (fscanf(input_file, "%ld", &val) != 1) {
        fprintf(stderr, "Error: Not enough input values in input.txt\n");
        exit(1);
    }
    return val;
}
double __VERIFIER_nondet_double() {
    init_input();
    double val;
    if (fscanf(input_file, "%lf", &val) != 1) {
        fprintf(stderr, "Error: Not enough input values in input.txt\n");
        exit(1);
    }
    return val;
}
float __VERIFIER_nondet_float() {
    init_input();
    float val;
    if (fscanf(input_file, "%f", &val) != 1) {
        fprintf(stderr, "Error: Not enough input values in input.txt\n");
        exit(1);
    }
    return val;
}