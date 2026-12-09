/*
 * init_image.c - writes the INITIAL temperature grid (before the first Jacobi
 * iteration) as a PPM image, using the project's own read_input(), initialize()
 * and write_image() from seq/misc.c. No iteration is performed.
 *
 * Differences from the images written by heat-seq / heat-omp / heat-mpi:
 *  - the full grid is written directly, without coarsen(): the original
 *    coarsen() skips the last row and column, so the bottom and right
 *    boundaries would be missing;
 *  - optional [border_px]: the boundary is only 1 pixel wide, so it can be
 *    drawn thicker for display (copies of the boundary values, display only).
 *
 * Build (Developer PowerShell for VS, from the repository folder):
 *   cl /O2 /I seq tools\init_image.c seq\misc.c /Fe:init_image.exe
 * Build (gcc):
 *   gcc -std=c11 -O2 -I seq tools/init_image.c seq/misc.c -o init_image -lm
 * Run (test.dat with the resolution set to 1024):
 *   init_image test_N1024.dat heat_initial_N1024.ppm 18
 */
#define _CRT_SECURE_NO_WARNINGS
#include <stdio.h>
#include <stdlib.h>
#include "heat.h"

int main(int argc, char *argv[])
{
    algoparam_t param;
    FILE *in, *out;
    int np, border, i, j, k;
    double *d;

    if (argc < 3) {
        fprintf(stderr, "Usage: %s <input file> <output.ppm> [border_px]\n", argv[0]);
        return 1;
    }
    in = fopen(argv[1], "r");
    out = fopen(argv[2], "w");
    if (!in || !out || !read_input(in, &param) || !initialize(&param)) {
        fprintf(stderr, "Error: cannot read the input or write the output\n");
        return 1;
    }
    np = param.resolution + 2;
    border = (argc >= 4) ? atoi(argv[3]) : 0;
    if (border < 1 || 2 * border >= np) border = 1;

    /* display copy: boundary rows and columns repeated 'border' times */
    d = (double *)malloc(sizeof(double) * np * np);
    if (!d) { fprintf(stderr, "Error: cannot allocate memory\n"); return 1; }
    for (i = 0; i < np * np; i++) d[i] = param.u[i];
    for (k = 0; k < border; k++)
        for (j = 0; j < np; j++) {
            d[k * np + j] = param.u[j];                                   /* top    */
            d[(np - 1 - k) * np + j] = param.u[(np - 1) * np + j];        /* bottom */
        }
    for (i = border; i < np - border; i++)
        for (k = 0; k < border; k++) {
            d[i * np + k] = param.u[i * np];                              /* left   */
            d[i * np + (np - 1 - k)] = param.u[i * np + (np - 1)];        /* right  */
        }

    write_image(out, d, np, np);
    fclose(out);
    fclose(in);
    free(d);
    finalize(&param);
    return 0;
}
