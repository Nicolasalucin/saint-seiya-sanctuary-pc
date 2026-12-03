# Reconstruye el mapa de funciones DESDE CERO: proyecto nuevo (import + analisis), aplicar simbolos y exportar, en un solo paso.
# Este es el procedimiento canonico de config\functions.csv: un proyecto al que se le aplicaron simbolos en varias tandas puede dar
# un resultado distinto (se vio una funcion con otro Size), asi que el archivo versionado debe salir de aqui.
#
#   powershell -ExecutionPolicy Bypass -File tools\ghidra\rebuild.ps1                    # deja el resultado en logs\rebuild\
#   ... -CsvOut config\functions.csv -TomlOut build\functions.toml                       # para actualizar los archivos reales
#   ... -Work logs\rebuild2 -CsvOut logs\rebuild2\functions.csv -TomlOut logs\rebuild2\functions.toml   # para comparar dos corridas
#
# El proyecto temporal vive SOLO bajo logs\ (se borra y se recrea cada vez; el script se niega a borrar cualquier otra ruta).
# El archivo es ASCII a proposito (PowerShell 5.1 y los acentos).
param(
    [string]$Work = 'logs\rebuild',
    [string]$CsvOut,
    [string]$TomlOut
)

$ErrorActionPreference = 'Stop'
Set-Location (Split-Path -Parent (Split-Path -Parent $PSScriptRoot))
# Se resuelve la ruta COMPLETA y se exige que quede estrictamente dentro de logs\ (un "logs\..\x" no pasa).
$logsRoot = [IO.Path]::GetFullPath((Join-Path (Get-Location).Path 'logs')).TrimEnd('\') + '\'
$workFull = [IO.Path]::GetFullPath((Join-Path (Get-Location).Path $Work)).TrimEnd('\') + '\'
if (-not $workFull.StartsWith($logsRoot, [StringComparison]::OrdinalIgnoreCase) -or $workFull -eq $logsRoot) {
    Write-Host "-Work debe estar estrictamente dentro de logs\ (recibi: $Work -> $workFull)" -ForegroundColor Red; exit 1
}
if (-not $CsvOut) { $CsvOut = Join-Path $Work 'functions.csv' }
if (-not $TomlOut) { $TomlOut = Join-Path $Work 'functions.toml' }

if (Test-Path -LiteralPath $Work) { Remove-Item -LiteralPath $Work -Recurse -Force }   # LiteralPath: sin comodines
New-Item -ItemType Directory -Force $Work | Out-Null
$proj = Join-Path $Work 'proj'

& powershell -NoProfile -ExecutionPolicy Bypass -File 'tools\ghidra\import.ps1' -Project $proj
if ($LASTEXITCODE -ne 0) { Write-Host "import fallo (codigo $LASTEXITCODE)" -ForegroundColor Red; exit $LASTEXITCODE }
& powershell -NoProfile -ExecutionPolicy Bypass -File 'tools\ghidra\export.ps1' -Project $proj -CsvOut $CsvOut -TomlOut $TomlOut
if ($LASTEXITCODE -ne 0) { Write-Host "export fallo (codigo $LASTEXITCODE)" -ForegroundColor Red; exit $LASTEXITCODE }

$h = (Get-FileHash -Algorithm SHA256 $CsvOut).Hash
Write-Host "CSV: $CsvOut"
Write-Host "sha256: $h"
