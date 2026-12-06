$ErrorActionPreference = "Stop"

$root = Split-Path -Parent (Split-Path -Parent $PSScriptRoot)
$frontend = Join-Path $root "frontend"
Push-Location $frontend
try {
    & npm.cmd run dev
} finally {
    Pop-Location
}
