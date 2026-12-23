# Installe Claudia dans ce dossier. Rien n'est telecharge sans ton accord, et rien n'est installe dans le systeme.
$ErrorActionPreference = 'Stop'
Set-Location (Join-Path $PSScriptRoot '..')
$py = 'import sys; sys.exit(sys.version_info < (3, 12))'
if (-not (Test-Path .venv\Scripts\python.exe)) {
    $exe = $null
    foreach ($c in @('py', 'python')) {
        if (Get-Command $c -ErrorAction SilentlyContinue) { & $c -c $py; if ($LASTEXITCODE -eq 0) { $exe = $c; break } }
    }
    if (-not $exe) { Write-Host 'Il faut Python 3.12 ou plus recent : https://www.python.org/downloads/'; exit 1 }
    & $exe -m venv .venv
}
$p = '.venv\Scripts\python.exe'
& $p -m claudia installer
& $p -m claudia raccourci
& $p -m claudia diagnostic
Write-Host ''
Write-Host 'Pour commencer : le raccourci Claudia sur le Bureau, ou  .venv\Scripts\python -m claudia demarrer'
