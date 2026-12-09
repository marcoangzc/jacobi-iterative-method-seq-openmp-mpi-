# cpds-heat for Visual Studio (Jacobi: Sequential, OpenMP, MPI)

Source: https://github.com/joaomlneto/cpds-heat (MIT License, see LICENSE)
Only the changes listed in [CHANGES.md](CHANGES.md) were made, so that the code compiles with Visual Studio (MSVC) and a sequential baseline exists.

```
cpds-heat-vs/
├── cpds-heat.sln        打开这个文件就有 3 个 project
├── seq/                 Sequential 版本 (heat-seq.c, solver-seq.c, misc.c, heat.h, test.dat)
├── omp/                 OpenMP 版本     (heat-omp.c, solver-omp.c, misc.c, heat.h, test.dat)
├── mpi/                 MPI 版本        (heat-mpi.c, solver-mpi.c, misc.c, heat.h, test.dat)
├── heat-seq/            heat-seq.vcxproj  (不开 OpenMP)
├── heat-omp/            heat-omp.vcxproj  (/openmp)
├── heat-mpi/            heat-mpi.vcxproj  (MS-MPI include / lib / msmpi.lib)
├── bench.ps1            跑全部 N 和 p，结果写进 results\
├── results/             我们这台机器跑出来的结果和图表（见下面）
├── tools/make_charts.py 从 results 的 CSV 画报告用的图
├── CHANGES.md           改了什么（报告里可以引用）
└── LICENSE
```

三个 `test.dat` 都是 Jacobi（第 3 行 = `0`）。

## 1. 需要的东西

- Visual Studio 2022 或更新版本，装 **Desktop development with C++**
- MPI 版本另外要装 **MS-MPI**：`msmpisetup.exe` 和 `msmpisdk.msi` 两个都要装（装完会有 `MSMPI_INC`、`MSMPI_LIB64` 环境变量）

## 2. Build

1. 双击 `cpds-heat.sln` 打开
2. 顶部工具栏选 **Release** 和 **x64**
3. **Build → Build Solution**

程序会在：

| 版本 | exe |
|---|---|
| Sequential | `heat-seq\x64\Release\heat-seq.exe` |
| OpenMP | `heat-omp\x64\Release\heat-omp.exe` |
| MPI | `heat-mpi\x64\Release\heat-mpi.exe` |

> project 用的是 VS 2026 的 toolset `v145`。如果你用 VS 2022，打开时 VS 会问要不要 retarget，选 OK（或在 Properties → General → Platform Toolset 改成 `v143`）。

不用 VS 界面也可以，在 **Developer PowerShell for VS** 里：

```
msbuild cpds-heat.sln /p:Configuration=Release /p:Platform=x64
```

### project 设置（如果要自己重新建 project）

| project | 设置 |
|---|---|
| heat-seq | 不要开 OpenMP Support |
| heat-omp | C/C++ → Language → **OpenMP Support → Yes (/openmp)** |
| heat-mpi | C/C++ → General → Additional Include Directories：`$(MSMPI_INC);$(MSMPI_INC)\x64`<br>Linker → General → Additional Library Directories：`$(MSMPI_LIB64)`<br>Linker → Input → Additional Dependencies 前面加 `msmpi.lib;` |

## 3. 快速测试

在 `cpds-heat-vs` 文件夹打开 PowerShell：

```
.\heat-seq\x64\Release\heat-seq.exe .\seq\test.dat
$env:OMP_NUM_THREADS=4; .\heat-omp\x64\Release\heat-omp.exe .\omp\test.dat
mpiexec -n 4 .\heat-mpi\x64\Release\heat-mpi.exe .\mpi\test.dat
```

三个都应该是 `Convergence to residual=0.000050: 15901 iterations`。

## 4. 跑 benchmark

插电、关掉其他程序、**不要让电脑睡眠**（sequential 版本用 wall-clock 计时，睡眠时间也会被算进去）：

```
powershell -ExecutionPolicy Bypass -File .\bench.ps1 -Mode seq -Exe .\heat-seq\x64\Release\heat-seq.exe -Procs 1
powershell -ExecutionPolicy Bypass -File .\bench.ps1 -Mode omp -Exe .\heat-omp\x64\Release\heat-omp.exe
powershell -ExecutionPolicy Bypass -File .\bench.ps1 -Mode mpi -Exe .\heat-mpi\x64\Release\heat-mpi.exe
```

默认：N = 256, 512, 1024, 2048；p = 1, 2, 4, 8, 16；每次最多 5000 iterations；每组跑 3 次。
可以改，例如 `-Sizes 512,1024 -Procs 1,2,4,8 -MaxIter 2000 -Repeats 5`。
从 Developer PowerShell 跑的话，compiler 版本会自动写进 `results\machine_info.txt`。

## 5. results 文件夹

| 文件 | 内容 |
|---|---|
| `machine_info.txt` | CPU、core 数、thread 数、RAM、GPU、OS、compiler、MPI 版本 |
| `results_<mode>_summary.csv` | bench.ps1 直接输出：平均 / 最小时间、speedup、efficiency、iterations、residual。**这里的 speedup / efficiency 不要用**（见下面） |
| `results_<mode>_raw.csv` | 每一次的原始时间 |
| `images/heat_N<N>.png` | 温度图（报告的 Visual Output） |
| `speedup_vs_seq.csv` | **报告表格用这个**：3 次 run 的 median 时间，speedup / efficiency 都是对 sequential 算的；`gflops_*` 栏是 GFLOP/s（每格 7 flops） |
| `charts/fig1_time` | 执行时间 vs p，每个 N 一格，虚线是 sequential 时间 |
| `charts/fig2_speedup` | Speedup（T_seq / T_p）vs p，点线是 ideal |
| `charts/fig3_efficiency` | Efficiency（speedup / p）vs p |
| `charts/fig4_seq_time` | Sequential 时间 vs N |
| `logs/bench_<mode>.log` | bench.ps1 的完整输出 |

每张图都有 `.png`（直接贴进 Word）和 `.svg`（向量图，Word 也能插入，放大不会糊）。
重跑 bench 之后更新图表：`python tools\make_charts.py`（只用 Python 标准库；PNG 用 Edge 生成）。

`runs_<mode>\` 里的 `.ppm` 原图很大（每个 N=2048 约 39 MB），没有放进 zip，重跑 bench 就会生成。

### 写报告时要注意

- **Speedup 一律用 sequential 时间当分母，时间用 median**：speedup = T_seq / T_p，`speedup_vs_seq.csv` 和图表都是这样算的。
  `results_omp_summary.csv` / `results_mpi_summary.csv` 里的 speedup 有两个问题，**不要放进报告**：
  1. 分母是 OpenMP / MPI 自己 p=1 的时间，不是 sequential。OpenMP p=1 比 sequential 慢很多（N=2048 median：77.5 s vs 54.9 s），所以 OpenMP 的 speedup 会被夸大。
  2. 用的是平均值，一次很慢的异常 run 就会把平均拉高（例如 OpenMP N=256 p=1 三次是 1.1 / 1.1 / 4.5 s）。median 不受这种单次异常影响。
- **GFLOP/s 用每格每次迭代 7 flops**：GFLOP/s = 7 × N² × iterations / (time × 10⁹)。
  `relax_jacobi()` 的 loop 里：`0.25 * (left + right + top + bottom)` = 3 加 + 1 乘，`utmp - u` = 1 减，`sum += diff * diff` = 1 乘 + 1 加，一共 7。
  原程序印出来的 MFlop/s 是用 11 算的（原作者没有说明 11 怎么来），所以 log 里的 MFlop/s 不要放进报告。
  N=2048：sequential 2.67、OpenMP 16 threads 13.08、MPI 16 processes 16.61 GFLOP/s。
- **N=2048 的最好结果**：OpenMP 16 threads **4.89×**，MPI 16 processes **6.21×**（对 sequential，median）。
- **正确性**：同一个 N，seq / omp / mpi 在所有 p 下的 iterations、residual 都一样，输出的图片也**逐 byte 相同**。
- `residual` 是每次迭代所有格子变化量的**平方和**，程序在 residual < 0.00005 或达到 MaxIter 时停止；这些 N 都跑满 5000 iterations。
- MPI 版本要求 N 能被 p 整除。
- 这台是笔电，有些 run 波动比较大；想要更稳的数字可以用更大的 `-Repeats`（例如 5）重跑，再执行 `python tools\make_charts.py`。
