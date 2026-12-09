# cpds-heat for Visual Studio (Jacobi: Sequential, OpenMP, MPI)

Source: https://github.com/joaomlneto/cpds-heat (MIT License, see LICENSE)
Only the changes listed in [CHANGES.md](CHANGES.md) were made, so that the code compiles with Visual Studio (MSVC) and a sequential baseline exists.

```
├── seq/          Sequential 版本 (heat-seq.c, solver-seq.c, misc.c, heat.h, test.dat)
├── omp/          OpenMP 版本     (heat-omp.c, solver-omp.c, misc.c, heat.h, test.dat)
├── mpi/          MPI 版本        (heat-mpi.c, solver-mpi.c, misc.c, heat.h, test.dat)
├── results/      machine_info.txt（测量用的电脑和软件版本）
├── CHANGES.md    跟原 repo 比改了什么
└── LICENSE
```

三个 `test.dat` 都是 Jacobi（第 3 行 = `0`）。

## 1. 需要的东西

- Visual Studio 2022 或更新版本，装 **Desktop development with C++**
- MPI 版本另外要装 **MS-MPI**：`msmpisetup.exe` 和 `msmpisdk.msi` 两个都要装（装完会有 `MSMPI_INC`、`MSMPI_LIB64` 环境变量）

## 2. Build

在 **Developer PowerShell for VS** 里，从 repo 根目录执行（Release 优化 `/O2`）：

```
cl /O2 /Fe:heat-seq.exe seq\heat-seq.c seq\solver-seq.c seq\misc.c
cl /O2 /openmp /Fe:heat-omp.exe omp\heat-omp.c omp\solver-omp.c omp\misc.c
cl /O2 /Fe:heat-mpi.exe /I"$env:MSMPI_INC" /I"$env:MSMPI_INC\x64" mpi\heat-mpi.c mpi\solver-mpi.c mpi\misc.c /link /LIBPATH:"$env:MSMPI_LIB64" msmpi.lib
```

也可以在 Visual Studio 里给每个版本建一个 Console App project（Release、x64），把对应文件夹的 `.c` / `.h` 加进去：

| project | 设置 |
|---|---|
| heat-seq | 不要开 OpenMP Support |
| heat-omp | C/C++ → Language → **OpenMP Support → Yes (/openmp)** |
| heat-mpi | C/C++ → General → Additional Include Directories：`$(MSMPI_INC);$(MSMPI_INC)\x64`<br>Linker → General → Additional Library Directories：`$(MSMPI_LIB64)`<br>Linker → Input → Additional Dependencies 前面加 `msmpi.lib;` |

## 3. 快速测试

在 repo 根目录打开 PowerShell：

```
.\heat-seq.exe .\seq\test.dat
$env:OMP_NUM_THREADS=4; .\heat-omp.exe .\omp\test.dat
mpiexec -n 4 .\heat-mpi.exe .\mpi\test.dat
```

三个都应该是 `Convergence to residual=0.000050: 15901 iterations`。

## 4. 测量方法

每个 N（256, 512, 1024, 2048）和每个 p（1, 2, 4, 8, 16），seq / omp / mpi 都用 5000 iterations 跑 **3 次**。
这些 run 是用一个 PowerShell 脚本自动执行和记录的（脚本没有放进这个 repo）。
OpenMP 用 `OMP_NUM_THREADS=p`，MPI 用 `mpiexec -n p`。测量时笔电插电、关掉其他程序。

## 5. 结果

测量用的电脑和软件版本在 `results/machine_info.txt`。完整的表格和图表在报告里。

### 说明

- **Speedup = T_seq / T_p**，分母是 sequential 程序的时间（不是并行程序用 1 个 thread 的时间），时间都用 3 次 run 的 **median**，一次异常慢的 run 不会影响结果。
- **GFLOP/s = 7 × N² × iterations / (time × 10⁹)**。
  `relax_jacobi()` 的 loop 里：`0.25 * (left + right + top + bottom)` = 3 加 + 1 乘，`utmp - u` = 1 减，`sum += diff * diff` = 1 乘 + 1 加，一共 7。
  原程序印出来的 MFlop/s 是用 11 算的（原作者没有说明 11 怎么来），所以我们不用那个数字。
- **N=2048 的最好结果**：OpenMP 16 threads **4.89×**（13.08 GFLOP/s），MPI 16 processes **6.21×**（16.61 GFLOP/s），sequential 2.67 GFLOP/s。
- **正确性**：同一个 N，seq / omp / mpi 在所有 p 下的 iterations、residual 都一样。
- `residual` 是每次迭代所有格子变化量的**平方和**，程序在 residual < 0.00005 或达到 MaxIter 时停止；这些 N 都跑满 5000 iterations。
- MPI 版本要求 N 能被 p 整除。
