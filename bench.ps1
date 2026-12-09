# bench.ps1 - runs the cpds-heat Jacobi solver for every N and p, and writes into results\
#   results_<mode>_raw.csv      every single run
#   results_<mode>_summary.csv  average time, speedup, efficiency, iterations, residual
#   machine_info.txt            CPU, cores, RAM, GPU, compiler (for the report)
#
# Usage (from the cpds-heat-vs folder, in PowerShell):
#   powershell -ExecutionPolicy Bypass -File .\bench.ps1 -Mode omp -Exe ".\heat-omp\x64\Release\heat-omp.exe"
#   powershell -ExecutionPolicy Bypass -File .\bench.ps1 -Mode mpi -Exe ".\heat-mpi\x64\Release\heat-mpi.exe"
#   powershell -ExecutionPolicy Bypass -File .\bench.ps1 -Mode seq -Exe ".\heat-seq\x64\Release\heat-seq.exe" -Procs 1
# Optional: -Sizes 256,512,1024,2048  -Procs 1,2,4,8,16  -MaxIter 5000  -Repeats 3

param(
    [Parameter(Mandatory = $true)][ValidateSet("omp", "mpi", "seq")][string]$Mode,
    [Parameter(Mandatory = $true)][string]$Exe,
    # string[], not int[]: with "powershell -File", "-Procs 1,2,4" arrives as one string,
    # which an int[] parameter would read as the number 124
    [string[]]$Sizes = @("256", "512", "1024", "2048"),
    [string[]]$Procs = @("1", "2", "4", "8", "16"),
    [int]$MaxIter = 5000,
    [int]$Repeats = 3
)

# "Continue", not "Stop": cl.exe and mpiexec print to stderr, which Windows PowerShell 5.1
# would otherwise turn into a fatal error. Real failures are caught by the checks below.
$ErrorActionPreference = "Continue"
$Sizes = @($Sizes -split ',' | Where-Object { $_.Trim() } | ForEach-Object { [int]$_.Trim() })
$Procs = @($Procs -split ',' | Where-Object { $_.Trim() } | ForEach-Object { [int]$_.Trim() })
$inv = [Globalization.CultureInfo]::InvariantCulture
$here = Split-Path -Parent $MyInvocation.MyCommand.Path
$Exe = (Resolve-Path $Exe).Path
$template = Get-Content (Join-Path $here "$Mode\test.dat")
$runDir = Join-Path $here "runs_$Mode"
$outDir = Join-Path $here "results"
New-Item -ItemType Directory -Force -Path $outDir | Out-Null
New-Item -ItemType Directory -Force -Path $runDir | Out-Null

# ---------- machine information (item 2 of the report checklist) ----------
$info = @()
$cpu = Get-CimInstance Win32_Processor | Select-Object -First 1
$info += "CPU            : $($cpu.Name.Trim())"
$info += "Physical cores : $($cpu.NumberOfCores)"
$info += "Logical threads: $($cpu.NumberOfLogicalProcessors)"
$info += "Base clock     : $($cpu.MaxClockSpeed) MHz"
$ramGB = [math]::Round((Get-CimInstance Win32_ComputerSystem).TotalPhysicalMemory / 1GB, 1)
$info += "RAM            : $ramGB GB"
foreach ($g in Get-CimInstance Win32_VideoController) { $info += "GPU            : $($g.Name)" }
$info += "OS             : $((Get-CimInstance Win32_OperatingSystem).Caption)"
$cl = Get-Command cl.exe -ErrorAction SilentlyContinue
if ($cl) {
    # cl prints its version banner on stderr: keep only the line that contains "Version"
    $ver = (& cl.exe 2>&1 | ForEach-Object { "$_" } | Where-Object { $_ -match 'Version' } | Select-Object -First 1)
    $info += "Compiler       : $ver"
} else {
    $info += "Compiler       : (open 'Developer PowerShell for VS' and run: cl   - copy the first line here)"
}
if ($Mode -eq "mpi") {
    $mp = (& mpiexec -help 2>&1 | Select-Object -First 1)
    $info += "MPI            : $mp"
}
$info += "Date           : $(Get-Date -Format 'yyyy-MM-dd HH:mm')"
$info | Set-Content (Join-Path $outDir "machine_info.txt")
$info | ForEach-Object { Write-Host $_ }

if ($Procs | Where-Object { $_ -gt $cpu.NumberOfLogicalProcessors }) {
    Write-Host "WARNING: some p are larger than the $($cpu.NumberOfLogicalProcessors) logical threads of this CPU." -ForegroundColor Yellow
}

# ---------- runs ----------
$raw = @()
foreach ($N in $Sizes) {
    # copy test.dat, replacing line 1 (iterations) and line 2 (resolution)
    $lines = @($template)
    $lines[0] = $lines[0] -replace '^\s*\d+', "$MaxIter"
    $lines[1] = $lines[1] -replace '^\s*\d+', "$N"
    $dat = Join-Path $runDir "test_N$N.dat"
    $lines | Set-Content $dat

    foreach ($p in $Procs) {
        if ($Mode -eq "mpi" -and ($N % $p) -ne 0) {
            Write-Host "skip N=$N p=$p (N must be divisible by p for the MPI version)" -ForegroundColor Yellow
            continue
        }
        for ($r = 1; $r -le $Repeats; $r++) {
            $ppm = Join-Path $runDir "heat_N${N}_p${p}.ppm"
            if ($Mode -ne "mpi") {  # omp and seq
                $env:OMP_NUM_THREADS = "$p"
                $out = & $Exe $dat $ppm 2>&1 | Out-String
            } else {
                $out = & mpiexec -n $p $Exe $dat $ppm 2>&1 | Out-String
            }
            $mt = [regex]::Match($out, 'Time:\s*([0-9.]+)')
            $mc = [regex]::Match($out, 'residual=([0-9.eE+\-]+):\s*(\d+) iterations')
            if (-not $mt.Success -or -not $mc.Success) {
                Write-Host "Could not read the output of N=$N p=$p. Program printed:" -ForegroundColor Red
                Write-Host $out
                throw "run failed"
            }
            $t = [double]::Parse($mt.Groups[1].Value, $inv)
            $row = [pscustomobject]@{
                mode = $Mode; N = $N; p = $p; run = $r
                time_s = $t
                iterations = [int]$mc.Groups[2].Value
                residual = $mc.Groups[1].Value
            }
            $raw += $row
            Write-Host ("{0} N={1,5} p={2,2} run {3}: {4,8:F3} s, {5} iterations, residual {6}" -f $Mode, $N, $p, $r, $t, $row.iterations, $row.residual)
        }
    }
}
$raw | Export-Csv (Join-Path $outDir "results_${Mode}_raw.csv") -NoTypeInformation

# ---------- summary: average time, speedup and efficiency against p = 1 ----------
$summary = @()
foreach ($N in $Sizes) {
    $rowsN = $raw | Where-Object { $_.N -eq $N }
    if (-not $rowsN) { continue }
    $base = ($rowsN | Where-Object { $_.p -eq 1 } | Measure-Object time_s -Average).Average
    foreach ($p in $Procs) {
        $rp = $rowsN | Where-Object { $_.p -eq $p }
        if (-not $rp) { continue }
        $avg = ($rp | Measure-Object time_s -Average).Average
        $speedup = if ($base) { $base / $avg } else { $null }
        $summary += [pscustomobject]@{
            mode = $Mode; N = $N; p = $p
            avg_time_s = [math]::Round($avg, 4)
            min_time_s = [math]::Round(($rp | Measure-Object time_s -Minimum).Minimum, 4)
            speedup = if ($speedup) { [math]::Round($speedup, 2) } else { "" }
            efficiency = if ($speedup) { [math]::Round($speedup / $p, 2) } else { "" }
            iterations = $rp[0].iterations
            residual = $rp[0].residual
        }
    }
}
$summary | Export-Csv (Join-Path $outDir "results_${Mode}_summary.csv") -NoTypeInformation
$summary | Format-Table -AutoSize
Write-Host "Done. Open results\results_${Mode}_summary.csv in Excel." -ForegroundColor Green
