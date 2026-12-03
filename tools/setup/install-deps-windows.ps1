# Instala las dependencias de desarrollo en Windows con winget.
# Por defecto NO instala nada: muestra que falta y que haria (modo simulacion).
#
#   powershell -ExecutionPolicy Bypass -File tools\setup\install-deps-windows.ps1            # solo informa
#   powershell -ExecutionPolicy Bypass -File tools\setup\install-deps-windows.ps1 -Install   # instala lo que falta
#   ... -Install -Only Git,CMake        # instala solo esos
#   ... -Wsl                            # ademas habilita WSL2 + Ubuntu 22.04 (requiere administrador y reinicio)
#
# Ghidra y sus extensiones NO estan en winget: se descargan a mano (ver el final de la salida).
# El archivo es ASCII a proposito: PowerShell 5.1 lee mal los .ps1 con acentos si no tienen BOM.
param(
    [switch]$Install,
    [string[]]$Only,
    [switch]$Wsl
)

$ErrorActionPreference = 'Continue'

function Test-Cmd([string]$name) { return [bool](Get-Command $name -ErrorAction SilentlyContinue) }

# Hay JDK solo si es >= 21 (igual que doctor.py): un Java viejo no sirve para Ghidra 12.
function Test-Jdk {
    $j = $null
    if ($env:JAVA_HOME -and (Test-Path "$env:JAVA_HOME\bin\java.exe")) { $j = "$env:JAVA_HOME\bin\java.exe" }
    elseif (Test-Cmd 'java') { $j = (Get-Command java).Source }
    if (-not $j) { return $false }
    $out = (& $j -version 2>&1 | Out-String)
    if ($out -match '"(\d+)') { return ([int]$Matches[1] -ge 21) }
    return $false
}

function Test-VsBuildTools {
    $vw = Join-Path ${env:ProgramFiles(x86)} 'Microsoft Visual Studio\Installer\vswhere.exe'
    if (-not (Test-Path $vw)) { return $false }
    $p = & $vw -latest -products * -requires Microsoft.VisualStudio.Component.VC.Tools.x86.x64 -property installationPath
    return [bool]$p
}

# Nombre corto, id de winget, como detectar que ya esta, argumentos extra de winget.
$packages = @(
    @{ Name = 'Git';        Id = 'Git.Git';                                   Present = { Test-Cmd 'git' };   Extra = @() },
    @{ Name = 'CMake';      Id = 'Kitware.CMake';                             Present = { Test-Cmd 'cmake' }; Extra = @() },
    @{ Name = 'Ninja';      Id = 'Ninja-build.Ninja';                         Present = { Test-Cmd 'ninja' }; Extra = @() },
    @{ Name = 'MSVC';       Id = 'Microsoft.VisualStudio.2022.BuildTools';    Present = { Test-VsBuildTools };
       Extra = @('--override', '--wait --quiet --add Microsoft.VisualStudio.Workload.VCTools --includeRecommended') },
    @{ Name = 'VulkanSDK';  Id = 'KhronosGroup.VulkanSDK';                    Present = { [bool]$env:VULKAN_SDK }; Extra = @() },
    @{ Name = 'JDK';        Id = 'EclipseAdoptium.Temurin.25.JDK';            Present = { Test-Jdk };         Extra = @() },
    @{ Name = 'PCSX2';      Id = 'PCSX2Team.PCSX2';                           Present = { [bool](winget list --id PCSX2Team.PCSX2 --exact 2>$null | Select-String 'PCSX2Team.PCSX2') }; Extra = @() },
    @{ Name = 'Node';       Id = 'OpenJS.NodeJS.LTS';                         Present = { Test-Cmd 'node' };  Extra = @() }
)

if (-not (Test-Cmd 'winget')) {
    Write-Host 'No se encontro winget. Instala "App Installer" desde Microsoft Store y volve a correr este script.' -ForegroundColor Red
    exit 1
}

if ($Install) { Write-Host 'MODO INSTALACION' -ForegroundColor Yellow } else { Write-Host 'MODO SIMULACION (no se instala nada; usa -Install para instalar)' -ForegroundColor Cyan }

$failed = @()
foreach ($p in $packages) {
    if ($Only -and ($Only -notcontains $p.Name)) { continue }
    if (& $p.Present) { Write-Host ("[ya esta]  {0}" -f $p.Name); continue }
    $cmd = @('install', '--id', $p.Id, '--exact', '--source', 'winget', '--accept-package-agreements', '--accept-source-agreements') + $p.Extra
    if (-not $Install) { Write-Host ("[falta]    {0}  ->  winget {1}" -f $p.Name, ($cmd -join ' ')); continue }
    Write-Host ("[instalo]  {0}" -f $p.Name) -ForegroundColor Yellow
    & winget @cmd
    if ($LASTEXITCODE -ne 0) { $failed += $p.Name; Write-Host ("  FALLO {0} (codigo {1})" -f $p.Name, $LASTEXITCODE) -ForegroundColor Red }
}

if ($Wsl) {
    if ($Install) { Write-Host '[instalo]  WSL2 + Ubuntu-22.04 (requiere administrador y reiniciar)'; wsl --install -d Ubuntu-22.04 }
    else { Write-Host '[falta?]   WSL2  ->  wsl --install -d Ubuntu-22.04  (administrador + reinicio)' }
}

Write-Host ''
Write-Host 'MANUAL: Ghidra no esta en winget.' -ForegroundColor Cyan
Write-Host '  1. Descarga Ghidra 12.1.x desde https://github.com/NationalSecurityAgency/ghidra/releases y descomprimilo (ej. C:\Tools\ghidra).'
Write-Host '  2. Defini la variable de usuario GHIDRA_INSTALL_DIR con esa carpeta.'
Write-Host '  3. Instala las extensiones ghidra-emotionengine-reloaded y ghidra-ps2sdk (releases de sus repos; File > Install Extensions).'
Write-Host '  4. Opcional, para el MCP de REA: npx rea-agents@latest setup --client claude_code'
Write-Host ''
Write-Host 'Al terminar, cerra y abri la terminal (para refrescar el PATH) y corre: python tools\setup\doctor.py'

if ($failed.Count -gt 0) { Write-Host ("Fallaron: {0}" -f ($failed -join ', ')) -ForegroundColor Red; exit 1 }
