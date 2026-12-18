<#
.SYNOPSIS
    Installe et lance LanguageTool en natif (Java 21, sans Docker) pour le correcteur de Platicame.

.DESCRIPTION
    Actions :
      install : telecharge LanguageTool-<Version>.zip depuis languagetool.org (environ 250 Mo)
                apres confirmation, verifie son empreinte SHA-256, puis l'extrait dans -InstallDir.
      start   : lance le serveur HTTP de LanguageTool sur -Port (8010 par defaut, comme
                PLATICAME_LANGUAGETOOL_URL) et attend qu'il reponde.
      stop    : arrete le serveur lance par ce script (PID memorise).
      status  : indique si le serveur repond.
    Sans action : install (si besoin) puis start.

.EXAMPLE
    powershell -ExecutionPolicy Bypass -File scripts\languagetool.ps1
    powershell -ExecutionPolicy Bypass -File scripts\languagetool.ps1 -Action stop
#>
param(
    [ValidateSet("auto", "install", "start", "stop", "status")]
    [string]$Action = "auto",
    [string]$InstallDir = (Join-Path $env:USERPROFILE ".platicame\languagetool"),
    [int]$Port = 8010,
    [string]$JavaExe = "",
    # Version figee et empreinte SHA-256 de son archive. languagetool.org ne publie pas
    # d'empreinte : celle-ci a ete calculee le 2026-12-18 sur le fichier telecharge.
    [string]$Version = "6.6",
    [string]$ExpectedSha256 = "53600506b399bb5ffe1e4c8dec794fd378212f14aaf38ccef9b6f89314d11631",
    [switch]$Yes
)

$ErrorActionPreference = "Stop"
$Url = "https://languagetool.org/download/LanguageTool-$Version.zip"
$PidFile = Join-Path $InstallDir "server.pid"
$LogFile = Join-Path $InstallDir "server.log"

function Find-Java21 {
    # Cherche un Java 21 ou plus : -JavaExe, JAVA_HOME, puis les dossiers d'installation habituels.
    $candidates = @()
    if ($JavaExe) { $candidates += $JavaExe }
    if ($env:JAVA_HOME) { $candidates += (Join-Path $env:JAVA_HOME "bin\java.exe") }
    foreach ($root in @("C:\Program Files\Eclipse Adoptium", "C:\Program Files\Java",
                        "C:\Program Files\Microsoft", "C:\Program Files\Zulu")) {
        if (Test-Path $root) {
            Get-ChildItem $root -Directory | Sort-Object Name -Descending | ForEach-Object {
                $candidates += (Join-Path $_.FullName "bin\java.exe")
            }
        }
    }
    $onPath = Get-Command java -ErrorAction SilentlyContinue
    if ($onPath) { $candidates += $onPath.Source }

    foreach ($exe in $candidates) {
        if (-not (Test-Path $exe)) { continue }
        # « java -version » ecrit sur stderr : on passe par cmd pour le recuperer sans erreur.
        $out = cmd /c "`"$exe`" -version 2>&1"
        if ("$out" -match 'version "(\d+)') {
            if ([int]$Matches[1] -ge 21) { return $exe }
        }
    }
    throw "Java 21 ou plus introuvable. Indiquez-le avec -JavaExe <chemin\java.exe>."
}

function Get-ServerJar {
    $jar = Get-ChildItem $InstallDir -Recurse -Filter "languagetool-server.jar" -ErrorAction SilentlyContinue |
        Select-Object -First 1
    if ($jar) { return $jar.FullName }
    return $null
}

function Test-Server {
    try {
        $r = Invoke-WebRequest -UseBasicParsing -TimeoutSec 3 "http://localhost:$Port/v2/languages"
        return $r.StatusCode -eq 200
    } catch {
        return $false
    }
}

function Install-LanguageTool {
    if (Get-ServerJar) {
        Write-Host "LanguageTool est deja installe dans $InstallDir."
        return
    }
    $size = "taille inconnue"
    try {
        $head = Invoke-WebRequest -UseBasicParsing -Method Head $Url
        $size = "{0:N0} Mo" -f ([int64]$head.Headers["Content-Length"] / 1MB)
    } catch { }
    Write-Host "Telechargement : LanguageTool-$Version.zip"
    Write-Host "  source : $Url"
    Write-Host "  taille : $size"
    Write-Host "  destination : $InstallDir"
    if (-not $Yes) {
        $answer = Read-Host "Confirmer le telechargement ? (o/N)"
        if ($answer -notmatch '^(o|oui|y|yes)$') { throw "Telechargement annule." }
    }
    New-Item -ItemType Directory -Force $InstallDir | Out-Null
    $zip = Join-Path $InstallDir "LanguageTool-$Version.zip"
    # curl.exe (fourni avec Windows 10) est bien plus rapide qu'Invoke-WebRequest pour 250 Mo.
    $curl = Get-Command curl.exe -ErrorAction SilentlyContinue
    if ($curl) {
        & $curl.Source -L --fail -o $zip $Url
        if ($LASTEXITCODE -ne 0) { throw "Echec du telechargement (curl, code $LASTEXITCODE)." }
    } else {
        $ProgressPreference = "SilentlyContinue"
        Invoke-WebRequest -UseBasicParsing -OutFile $zip $Url
    }
    $hash = (Get-FileHash -Algorithm SHA256 -Path $zip).Hash.ToLowerInvariant()
    if ($hash -ne $ExpectedSha256.ToLowerInvariant()) {
        Remove-Item $zip
        throw "Empreinte SHA-256 inattendue ($hash) : archive supprimee, rien n'est extrait."
    }
    Write-Host "Empreinte SHA-256 verifiee."
    Write-Host "Extraction..."
    Expand-Archive -Path $zip -DestinationPath $InstallDir -Force
    Remove-Item $zip
    if (-not (Get-ServerJar)) { throw "languagetool-server.jar introuvable apres extraction." }
    Write-Host "LanguageTool installe."
}

function Start-LanguageTool {
    if (Test-Server) {
        Write-Host "LanguageTool repond deja sur le port $Port."
        return
    }
    $jar = Get-ServerJar
    if (-not $jar) { throw "LanguageTool n'est pas installe : lancez d'abord -Action install." }
    $java = Find-Java21
    Write-Host "Java : $java"
    # Sans --allow-origin : seul le backend (pas un navigateur) interroge LanguageTool.
    $javaArgs = @("-Xms256m", "-Xmx1g", "-cp", "`"$jar`"", "org.languagetool.server.HTTPServer",
                  "--port", "$Port")
    $proc = Start-Process -FilePath $java -ArgumentList $javaArgs -WorkingDirectory (Split-Path $jar) `
        -WindowStyle Hidden -RedirectStandardOutput $LogFile -RedirectStandardError "$LogFile.err" `
        -PassThru
    Set-Content -Path $PidFile -Value $proc.Id -Encoding ascii
    Write-Host "Demarrage (PID $($proc.Id))..."
    for ($i = 0; $i -lt 60; $i++) {
        Start-Sleep -Seconds 1
        if (Test-Server) {
            Write-Host "LanguageTool pret : http://localhost:$Port"
            return
        }
        if ($proc.HasExited) { throw "Le serveur s'est arrete. Voir $LogFile et $LogFile.err." }
    }
    throw "LanguageTool ne repond pas apres 60 s. Voir $LogFile."
}

function Stop-LanguageTool {
    if (-not (Test-Path $PidFile)) {
        Write-Host "Aucun serveur lance par ce script."
        return
    }
    $serverPid = [int](Get-Content $PidFile)
    $proc = Get-Process -Id $serverPid -ErrorAction SilentlyContinue
    if (-not $proc) {
        Write-Host "Processus $serverPid deja arrete."
    } elseif ($proc.ProcessName -notmatch '^javaw?$') {
        # Le PID a pu etre reutilise par un autre programme depuis le lancement : on n'y touche pas.
        Write-Host "Le PID $serverPid est maintenant '$($proc.ProcessName)', pas Java : rien n'est arrete."
    } else {
        Stop-Process -Id $serverPid -Force
        Write-Host "LanguageTool arrete (PID $serverPid)."
    }
    Remove-Item $PidFile
}

switch ($Action) {
    "install" { Install-LanguageTool }
    "start" { Start-LanguageTool }
    "stop" { Stop-LanguageTool }
    "status" {
        if (Test-Server) { Write-Host "LanguageTool repond sur le port $Port." }
        else { Write-Host "LanguageTool ne repond pas sur le port $Port."; exit 1 }
    }
    default { Install-LanguageTool; Start-LanguageTool }
}
