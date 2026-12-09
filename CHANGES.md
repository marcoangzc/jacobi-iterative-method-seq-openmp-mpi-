# Changes from the original repository

Base code: João Neto and Fotios Papaodyssefs, *cpds-heat*, https://github.com/joaomlneto/cpds-heat (MIT License).
The Jacobi algorithm, the OpenMP parallelisation and the MPI parallelisation are unchanged.
Only the following portability changes were made so the code compiles with Microsoft Visual Studio (MSVC) on Windows,
plus a sequential version used as the baseline for speedup.
Every changed line is marked with a `[VS]` comment (portability) or a `[SEQ]` comment (sequential version).

## Portability changes (`[VS]`)

| File | Change | Reason |
|---|---|---|
| `omp/misc.c` | `wtime()` now returns `omp_get_wtime()`; `<sys/time.h>` replaced by `<omp.h>` | `gettimeofday()` and `<sys/time.h>` exist only on Linux/Unix |
| `mpi/misc.c` | `wtime()` now returns `MPI_Wtime()`; `<sys/time.h>` replaced by `<mpi.h>` | same as above |
| `omp/heat-omp.c`, `mpi/heat-mpi.c` | `inline void swap(...)` changed to `static void swap(...)` | a non-static `inline` function is not portable in C |
| `omp/misc.c`, `mpi/misc.c`, `omp/heat-omp.c`, `mpi/heat-mpi.c` | `#define _CRT_SECURE_NO_WARNINGS` added at the top | MSVC treats `fopen`/`fscanf` as errors in new projects (SDL checks) |
| `omp/solver-omp.c` | in the 4 loops under `#pragma omp parallel for`, `for (int ii=0; ...)` became `int ii;` before the pragma and `for (ii=0; ...)` | MSVC's `/openmp` (OpenMP 2.0) rejects a loop variable declared inside the `for` in C code (error C3015). Same loop, same schedule, same result |
| `mpi/test.dat` | algorithm changed from 2 (Gauss-Seidel) to 0 (Jacobi) | the project uses the Jacobi method |

## Sequential version (`[SEQ]`)

`seq/` was made from `omp/`:

| File | Change |
|---|---|
| `seq/solver-seq.c` | every `#pragma omp` line removed; `omp_get_max_threads()` replaced by 1, so the whole grid is one block |
| `seq/heat-seq.c` | `max_threads` is always 1 |
| `seq/heat.h` | `<omp.h>` removed |
| `seq/misc.c` | `wtime()` uses the standard C11 `timespec_get()` instead of `omp_get_wtime()` |

Checked: for every N, seq, omp and mpi stop at the same iteration with the same residual and write byte-identical images.

## Added files (not part of the original repository)

`cpds-heat.sln` and `heat-seq/`, `heat-omp/`, `heat-mpi/` (Visual Studio projects), `bench.ps1` (runs all problem sizes and process counts and writes CSV results into `results/`), `results/` (our measurements), `tools/init_image.c` (writes the initial temperature grid before the first iteration, using the original `read_input()`, `initialize()` and `write_image()`), `README.md`, `CHANGES.md`, `.gitignore`.

Removed: Linux cluster scripts (`submit-*.sh`), Extrae tracing files and the CUDA folder, which are not used.
