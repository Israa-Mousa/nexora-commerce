<#
  Nexora Commerce - save a copy of the live Render database on this computer.

  Read only: nothing on Render is changed.
  1. In Render: Dashboard > nexora-db > Connect > click the copy icon next to "External Database URL".
  2. Run from the project folder:
       powershell -ExecutionPolicy Bypass -File .\nexora-backup-render.ps1
  The file is saved in storage\app\nexora-backups\render-backup-<date>.jsonl (not pushed to GitHub).
  Put it back into the same Render database with:
       powershell -ExecutionPolicy Bypass -File .\nexora-db-to-render.ps1 -RestoreBackup <file>
#>
$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $MyInvocation.MyCommand.Path
Set-Location $root

$php = Join-Path $env:LOCALAPPDATA 'Microsoft\WinGet\Packages\PHP.PHP.8.4_Microsoft.Winget.Source_8wekyb3d8bbwe\php.exe'
if (-not (Test-Path $php)) { $php = (Get-Command php -ErrorAction Stop).Source }
$extDir = Join-Path (Split-Path -Parent $php) 'ext'
if (-not (Test-Path (Join-Path $extDir 'php_pdo_pgsql.dll'))) { throw "php_pdo_pgsql.dll was not found in $extDir" }

$url = "$(Get-Clipboard -Raw)".Trim()
if ($url.StartsWith('postgres')) {
    Write-Host 'Using the Render database URL from the clipboard.'
    Set-Clipboard -Value ' '   # clear it so the password does not stay in the clipboard
} else {
    $secure = Read-Host 'Paste the External Database URL from Render (hidden)' -AsSecureString
    $url = [Runtime.InteropServices.Marshal]::PtrToStringBSTR([Runtime.InteropServices.Marshal]::SecureStringToBSTR($secure))
}
if (-not $url.StartsWith('postgres')) { throw 'That does not look like a PostgreSQL URL (it should start with postgresql://).' }

$env:NEXORA_PG_URL = $url
try {
    & $php -d "extension_dir=$extDir" -d extension=pdo_pgsql -d extension=mbstring (Join-Path $root 'tools\nexora-mysql-to-pgsql.php') --backup-only
    if ($LASTEXITCODE -ne 0) { throw 'The backup did not finish - see the messages above.' }
    Write-Host 'Done.' -ForegroundColor Green
} finally {
    Remove-Item Env:\NEXORA_PG_URL -ErrorAction SilentlyContinue
    $url = $null
}
