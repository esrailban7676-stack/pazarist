<#
.SYNOPSIS
    Pazarist MySQL 8.0 / MariaDB 10.4.32 Tarih Damgalı Yedekleme ve Geri Yükleme Betiği.
    Hassas veritabanı bilgilerini yalnızca proje kökündeki .env dosyasından okur.
.EXAMPLE
    .\scripts\backup_db.ps1
    .\scripts\backup_db.ps1 -RestoreFile .\backups\pazarist_20261220_030000.sql
#>
param(
    [string]$RestoreFile = ""
)

$ErrorActionPreference = "Stop"
$ProjectRoot = Split-Path -Parent $PSScriptRoot
$EnvFile = Join-Path $ProjectRoot ".env"

if (-not (Test-Path $EnvFile)) {
    Write-Error "HATA: .env dosyası bulunamadı ($EnvFile). Önce .env.example veya .env.production.example şablonundan .env oluşturun."
    exit 1
}

$EnvVars = @{}
Get-Content $EnvFile -Encoding UTF8 | ForEach-Object {
    $line = $_.Trim()
    if ($line -and -not $line.StartsWith("#") -and $line.Contains("=")) {
        $parts = $line.Split("=", 2)
        $EnvVars[$parts[0].Trim()] = $parts[1].Trim()
    }
}

$DbHost = if ($EnvVars["DB_HOST"]) { $EnvVars["DB_HOST"] } else { "127.0.0.1" }
$DbPort = if ($EnvVars["DB_PORT"]) { $EnvVars["DB_PORT"] } else { "3306" }
$DbName = if ($EnvVars["DB_NAME"]) { $EnvVars["DB_NAME"] } else { "pazarist_db" }
$DbUser = if ($EnvVars["DB_USER"]) { $EnvVars["DB_USER"] } else { "root" }
$DbPass = $EnvVars["DB_PASSWORD"]

$env:MYSQL_PWD = $DbPass

try {
    if ($RestoreFile) {
        if (-not (Test-Path $RestoreFile)) {
            Write-Error "HATA: Geri yüklenecek SQL dosyası bulunamadı: $RestoreFile"
            exit 1
        }
        Write-Host "Veritabanı geri yükleniyor ($DbName <- $RestoreFile)..."
        Get-Content -Raw -Encoding UTF8 $RestoreFile | & mysql -h $DbHost -P $DbPort -u $DbUser $DbName
        if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
        Write-Host "Geri yükleme başarıyla tamamlandı."
    } else {
        $BackupDir = Join-Path $ProjectRoot "backups"
        if (-not (Test-Path $BackupDir)) {
            New-Item -ItemType Directory -Path $BackupDir | Out-Null
        }
        $Timestamp = Get-Date -Format "yyyyMMdd_HHmmss"
        $OutFile = Join-Path $BackupDir "${DbName}_${Timestamp}.sql"

        Write-Host "Veritabanı yedeği alınıyor ($DbName -> $OutFile)..."
        & mysqldump -h $DbHost -P $DbPort -u $DbUser --single-transaction --routines --triggers --default-character-set=utf8mb4 $DbName | Out-File -FilePath $OutFile -Encoding UTF8
        if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
        Write-Host "Yedekleme tamamlandı: $OutFile"
    }
} finally {
    Remove-Item Env:MYSQL_PWD -ErrorAction SilentlyContinue
}
