# CPU por hilo de un proceso en marcha (Windows PowerShell 5.1): toma dos instantaneas de TotalProcessorTime de cada hilo con
# -Seconds de diferencia y muestra el porcentaje de un nucleo que uso cada uno (100 = un nucleo entero).
# Sirve para ver que hilo de ps2run (emulacion, VU, dibujo, ...) esta saturado. Los hilos no tienen nombre en esta API:
# se identifican por su porcentaje y por las cifras de PS2_WAIT_STATS (la CPU propia del hilo de emulacion en ms/frame).
#
# Uso:  powershell -NoProfile -ExecutionPolicy Bypass -File tools/perf/thread_cpu.ps1 [-Name ps2run] [-Seconds 15] [-Top 10]
# Sale con 1 si el proceso no existe o desaparece durante la medicion.
param(
    [string]$Name = "ps2run",
    [double]$Seconds = 15,
    [int]$Top = 10
)

function Get-ThreadTimes([string]$procName) {
    $procs = @(Get-Process -Name $procName -ErrorAction SilentlyContinue)
    if ($procs.Count -eq 0) { return $null }
    $table = @{}
    foreach ($t in $procs[0].Threads) {
        try { $table[$t.Id] = $t.TotalProcessorTime.TotalMilliseconds } catch { }
    }
    return $table
}

if ($Seconds -le 0) { Write-Error "-Seconds debe ser positivo"; exit 1 }
$t0 = Get-ThreadTimes $Name
if ($null -eq $t0) { Write-Error "no hay un proceso llamado '$Name'"; exit 1 }
$clock = [System.Diagnostics.Stopwatch]::StartNew()
Start-Sleep -Milliseconds ([int]($Seconds * 1000))
$t1 = Get-ThreadTimes $Name
$elapsed = $clock.Elapsed.TotalMilliseconds
if ($null -eq $t1) { Write-Error "el proceso '$Name' termino durante la medicion"; exit 1 }

$rows = foreach ($id in $t1.Keys) {
    if ($t0.ContainsKey($id)) {
        [pscustomobject]@{ Hilo = $id; PorcentajeDeUnNucleo = [math]::Round(100.0 * ($t1[$id] - $t0[$id]) / $elapsed, 1) }
    }
}
$rows = @($rows | Sort-Object PorcentajeDeUnNucleo -Descending)
$total = ($rows | Measure-Object PorcentajeDeUnNucleo -Sum).Sum
Write-Output ("hilos medidos: {0} en {1:N1} s; CPU total del proceso {2:N1} % de un nucleo" -f $rows.Count, ($elapsed / 1000.0), $total)
$rows | Select-Object -First $Top | ForEach-Object { Write-Output ("hilo {0,6}  {1,6:N1} %" -f $_.Hilo, $_.PorcentajeDeUnNucleo) }
exit 0
