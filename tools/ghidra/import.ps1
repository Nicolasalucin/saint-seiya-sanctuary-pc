# Importa el ELF extraido en un proyecto de Ghidra y lo analiza (headless). Se corre UNA vez: es lento.
# Nunca borra ni reimporta un proyecto existente (se pierden horas de analisis); si ya existe, se niega.
#
#   powershell -ExecutionPolicy Bypass -File tools\ghidra\import.ps1
#
# Requisitos: GHIDRA_INSTALL_DIR, JDK >= 21 y la extension ghidra-emotionengine-reloaded (ver docs/SETUP-WINDOWS.md).
# Procesador: r5900:LE:32:default (id confirmado en emotionengine.ldefs de la extension).
# El archivo es ASCII a proposito: PowerShell 5.1 lee mal los .ps1 con acentos si no tienen BOM.
param(
    [string]$Elf = 'extracted\SLES_532.01',
    [string]$Project = 'ghidra_project',
    [string]$Name = 'SaintSeiya',
    [int]$TimeoutSeconds = 7200
)

$ErrorActionPreference = 'Stop'
# Se trabaja con rutas relativas a la raiz del repo: el lanzador de Ghidra tiene problemas con rutas con espacios.
Set-Location (Split-Path -Parent (Split-Path -Parent $PSScriptRoot))
$env:Path = [Environment]::GetEnvironmentVariable('Path', 'Machine') + ';' + [Environment]::GetEnvironmentVariable('Path', 'User')

$ghidra = [Environment]::GetEnvironmentVariable('GHIDRA_INSTALL_DIR', 'User')
if (-not $ghidra) { $ghidra = $env:GHIDRA_INSTALL_DIR }
$analyze = Join-Path $ghidra 'support\analyzeHeadless.bat'
if (-not (Test-Path $analyze)) { Write-Host "No se encuentra $analyze (GHIDRA_INSTALL_DIR)." -ForegroundColor Red; exit 1 }
if (-not (Test-Path $Elf)) { Write-Host "No existe $Elf. Corre antes: python tools\iso\extract.py" -ForegroundColor Red; exit 1 }
if (Test-Path (Join-Path $Project "$Name.gpr")) {
    Write-Host "El proyecto $Project\$Name ya existe. No se reimporta (se perderia el analisis y los renombres)." -ForegroundColor Yellow
    exit 1
}

New-Item -ItemType Directory -Force $Project | Out-Null
New-Item -ItemType Directory -Force 'logs' | Out-Null
Write-Host "Importando y analizando $Elf (puede tardar bastante)..."
& $analyze $Project $Name -import $Elf -processor 'r5900:LE:32:default' -analysisTimeoutPerFile $TimeoutSeconds
if ($LASTEXITCODE -ne 0) { Write-Host "analyzeHeadless termino con codigo $LASTEXITCODE" -ForegroundColor Red; exit $LASTEXITCODE }
Write-Host 'Listo. Siguiente: tools\ghidra\export.ps1'
