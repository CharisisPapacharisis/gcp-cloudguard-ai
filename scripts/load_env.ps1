# Load repository .env assignments into the current PowerShell process.
$EnvironmentFile = Join-Path (Split-Path -Parent $PSScriptRoot) ".env"

Get-Content -LiteralPath $EnvironmentFile | ForEach-Object {
    if ($_ -match '^\s*([A-Za-z_][A-Za-z0-9_]*)=(.*)$') {
        [Environment]::SetEnvironmentVariable(
            $matches[1], $matches[2].Trim().Trim('"', "'"), "Process"
        )
    }
}
