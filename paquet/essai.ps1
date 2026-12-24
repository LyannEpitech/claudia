# Essaie l'installateur comme une vraie personne. Fait pour une machine jetable (CI).
param([string]$V)
$ErrorActionPreference = 'Stop'
if ($env:CI -ne 'true') { throw "Ce script installe et retire un programme : reserve a la CI." }
function Verifie($quoi, $ok) { if (-not $ok) { throw "Echec : $quoi" }; Write-Host "ok  $quoi" }
function Installe { $p = Start-Process "$PWD\dist\Claudia-Windows-x64.exe" '/VERYSILENT','/SUPPRESSMSGBOXES','/NORESTART' -Wait -PassThru; Verifie 'installation' ($p.ExitCode -eq 0) }
$avant = [Environment]::GetEnvironmentVariable('Path', 'User')
Installe
$app = "$env:LOCALAPPDATA\Programs\Claudia"; $cmd = "$app\bin\claudia.cmd"; $py = "$app\python\python.exe"
Verifie 'PATH' ([Environment]::GetEnvironmentVariable('Path', 'User') -like "*$app\bin*")
Verifie 'menu Demarrer' (Test-Path "$env:APPDATA\Microsoft\Windows\Start Menu\Programs\Claudia.lnk")
$t = New-Item -ItemType Directory "$env:TEMP\essai claudia"; Push-Location $t
'raise SystemExit("module du dossier courant")' | Set-Content claudia.py; Copy-Item claudia.py json.py
Verifie 'version' ((& $cmd --version) -eq $V)
& $cmd demarrer coeur; Verifie 'demarrage' ($LASTEXITCODE -eq 0)
& $cmd etat
& $cmd installer voix; Verifie 'voix telechargee' ($LASTEXITCODE -eq 0)
& $py -Ps -c "import os, faster_whisper; from claudia.voix.service import Parleur; Parleur()._piper()('Bonjour.', 'essai.wav'); assert os.path.getsize('essai.wav') > 10000"
Verifie 'la voix parle' ($LASTEXITCODE -eq 0)
Pop-Location
Installe   # par-dessus, pendant qu'elle tourne : une mise a jour
Verifie 'mise a jour' ((& $cmd --version) -eq $V)
& $cmd demarrer coeur; Verifie 'redemarrage' ($LASTEXITCODE -eq 0)
$p = Start-Process "$app\unins000.exe" '/VERYSILENT','/SUPPRESSMSGBOXES','/NORESTART' -Wait -PassThru
Verifie 'retrait' ($p.ExitCode -eq 0)
for ($i = 0; $i -lt 60 -and (Test-Path $py); $i++) { Start-Sleep -Milliseconds 500 }
Verifie 'fichiers retires' (-not (Test-Path $py))
Verifie 'plus rien ne tourne' (-not (Get-Process pythonw -ErrorAction SilentlyContinue | Where-Object { $_.Path -like "$app*" }))
Verifie 'PATH rendu' (([Environment]::GetEnvironmentVariable('Path', 'User') -replace ';$') -eq ($avant -replace ';$'))
