# Creates a timestamped PostgreSQL SQL backup from the running Docker db container.
$ErrorActionPreference = "Stop"

$BackupDir = Join-Path $PSScriptRoot "..\backups"
New-Item -ItemType Directory -Force -Path $BackupDir | Out-Null

$Stamp = Get-Date -Format "yyyyMMdd_HHmmss"
$OutFile = Join-Path $BackupDir "lectio_$Stamp.sql"

Write-Host "Backing up Lectio PostgreSQL database to $OutFile..."
docker compose exec -T db pg_dump -U lectio lectio | Out-File -FilePath $OutFile -Encoding utf8
Write-Host "Backup complete."
