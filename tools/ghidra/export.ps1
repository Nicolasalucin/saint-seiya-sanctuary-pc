# Aplica los simbolos de config\symbols\ al proyecto de Ghidra y exporta la lista de funciones.
#
#   powershell -ExecutionPolicy Bypass -File tools\ghidra\export.ps1
#   ... -SkipSymbols      solo exporta (no modifica el proyecto)
#
# Salidas:
#   config\functions.csv   Name,Start,End,Size de cada funcion (sin bytes del juego)
#   build\functions.toml   configuracion para PS2Recomp (ignorada por git: trae rutas absolutas de esta maquina)
# Las salidas se escriben primero a archivos temporales y solo se mueven a su lugar si todo salio bien: una exportacion
# fallida NO borra ni pisa la salida anterior. Cada corrida usa logs nuevos (Ghidra anexa a los logs existentes, y un error
# viejo no debe hacer fallar una corrida buena, ni una linea vieja dar por buena una mala).
# El exportador es ExportPS2Functions.java de PS2Recomp (GPL-3.0), sin cambios; se le pasan las rutas con un .properties
# porque en modo headless no hay dialogos. El archivo es ASCII a proposito (PowerShell 5.1 y los acentos).
param(
    [string]$Name = 'SaintSeiya',
    [string]$Project = 'ghidra_project',
    [string]$Program = 'SLES_532.01',
    [string]$CsvOut = 'config\functions.csv',
    [string]$TomlOut = 'build\functions.toml',
    [string]$SymbolsDir = 'config\symbols',
    [switch]$SkipSymbols
)

$ErrorActionPreference = 'Stop'
Set-Location (Split-Path -Parent (Split-Path -Parent $PSScriptRoot))
$env:Path = [Environment]::GetEnvironmentVariable('Path', 'Machine') + ';' + [Environment]::GetEnvironmentVariable('Path', 'User')

$ghidra = [Environment]::GetEnvironmentVariable('GHIDRA_INSTALL_DIR', 'User')
if (-not $ghidra) { $ghidra = $env:GHIDRA_INSTALL_DIR }
$analyze = Join-Path $ghidra 'support\analyzeHeadless.bat'
if (-not (Test-Path $analyze)) { Write-Host "No se encuentra $analyze (GHIDRA_INSTALL_DIR)." -ForegroundColor Red; exit 1 }
if (-not (Test-Path (Join-Path $Project "$Name.gpr"))) { Write-Host "No existe el proyecto $Project\$Name. Corre antes tools\ghidra\import.ps1" -ForegroundColor Red; exit 1 }

New-Item -ItemType Directory -Force 'logs', 'build', 'config' | Out-Null
New-Item -ItemType Directory -Force (Split-Path -Parent $CsvOut), (Split-Path -Parent $TomlOut) | Out-Null
$csvTmp = "$CsvOut.tmp"
$tomlTmp = "$TomlOut.tmp"
Remove-Item $csvTmp, $tomlTmp -ErrorAction SilentlyContinue

# Acepta rutas relativas a la raiz del repo o absolutas.
function Resolve-Full([string]$Path) {
    if ([IO.Path]::IsPathRooted($Path)) { return ($Path -replace '\\', '/') }
    return (((Get-Location).Path + '\' + $Path) -replace '\\', '/')
}
$csvAbs = Resolve-Full $csvTmp
$tomlAbs = Resolve-Full $tomlTmp
# En modo headless la clave de cada askFile es "<titulo> <texto del boton>" (ver GhidraScript.askFile).
$props = @(
    "Choose output TOML config file Save=$tomlAbs",
    "Choose output CSV file Save=$csvAbs"
)
Set-Content -Path 'logs\ExportPS2Functions.properties' -Value $props -Encoding ASCII

# Ghidra headless sale con codigo 0 aunque un script falle: se lee el log de ESTA corrida buscando errores de script.
function Assert-NoScriptError([string]$LogPath, [string]$What) {
    $bad = Select-String -Path $LogPath -Pattern 'SCRIPT ERROR|GhidraScriptLoadException|Unable to compile' -ErrorAction SilentlyContinue
    if ($bad) {
        Write-Host "$What fallo (ver $LogPath):" -ForegroundColor Red
        $bad | Select-Object -First 5 | ForEach-Object { Write-Host ("  " + $_.Line) }
        exit 1
    }
}

# Los WARNING de Java salen por stderr; con 'Stop' PowerShell 5.1 los trataria como errores de la llamada.
function Invoke-Ghidra([string[]]$GhidraArgs) {
    $prev = $ErrorActionPreference
    $ErrorActionPreference = 'Continue'
    try { & $analyze @GhidraArgs | Out-Host } finally { $ErrorActionPreference = $prev }   # Out-Host: que la funcion devuelva SOLO el codigo
    return [int]$LASTEXITCODE
}

if (-not $SkipSymbols) {
    Write-Host "Aplicando simbolos de $SymbolsDir ..."
    Remove-Item 'logs\ghidra-apply.log' -ErrorAction SilentlyContinue
    $code = Invoke-Ghidra @($Project, $Name, '-process', $Program, '-noanalysis', '-log', 'logs\ghidra-apply.log', '-scriptPath', 'tools\ghidra', '-postScript', 'ApplySymbols.java', $SymbolsDir)
    if ($code -ne 0) { Write-Host "ApplySymbols fallo (codigo $code)" -ForegroundColor Red; exit $code }
    Assert-NoScriptError 'logs\ghidra-apply.log' 'ApplySymbols'
    if (-not (Select-String -Path 'logs\ghidra-apply.log' -Pattern 'total aplicados' -Quiet)) { Write-Host 'ApplySymbols no informo "total aplicados"' -ForegroundColor Red; exit 1 }
}

Write-Host 'Exportando funciones ...'
Remove-Item 'logs\ghidra-export-run.log' -ErrorAction SilentlyContinue
$code = Invoke-Ghidra @($Project, $Name, '-process', $Program, '-noanalysis', '-readOnly', '-log', 'logs\ghidra-export-run.log', '-scriptPath', 'tools\ghidra', '-propertiesPath', 'logs', '-postScript', 'ExportPS2Functions.java')
if ($code -ne 0) { Write-Host "ExportPS2Functions fallo (codigo $code)" -ForegroundColor Red; exit $code }
Assert-NoScriptError 'logs\ghidra-export-run.log' 'ExportPS2Functions'

$exported = Select-String -Path 'logs\ghidra-export-run.log' -Pattern 'Exported (\d+) functions and (\d+) (executable )?labels' | Select-Object -First 1
if (-not $exported -or [int]$exported.Matches[0].Groups[1].Value -le 0) { Write-Host 'El exportador no informo funciones exportadas.' -ForegroundColor Red; exit 1 }
foreach ($f in $csvTmp, $tomlTmp) {
    if (-not (Test-Path $f) -or (Get-Item $f).Length -eq 0) { Write-Host "No se genero $f (o esta vacio)" -ForegroundColor Red; exit 1 }
}
$rows = (Get-Content $csvTmp | Measure-Object -Line).Lines
if ($rows -lt 2) { Write-Host "$csvTmp no tiene filas" -ForegroundColor Red; exit 1 }

# Todo bien: recien ahora se reemplazan las salidas anteriores.
Move-Item -Force $csvTmp $CsvOut
Move-Item -Force $tomlTmp $TomlOut
Write-Host ("Listo: {0} y {1} ({2})" -f $CsvOut, $TomlOut, $exported.Matches[0].Value)
