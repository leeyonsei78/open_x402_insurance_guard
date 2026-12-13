param(
    [switch]$Resume,
    [string]$Config,
    [string]$Output,
    [int]$DataSeed = 42,
    [string]$Python = "python"
)
$ErrorActionPreference = "Stop"
$options = @("-m", "research.model_dependency.scripts.run")
if ($PSBoundParameters.ContainsKey("DataSeed")) { $options += @("--data-seed", "$DataSeed") }
if ($Config) { $options += @("--config", $ExecutionContext.SessionState.Path.GetUnresolvedProviderPathFromPSPath($Config)) }
if ($Output) { $options += @("--output", $ExecutionContext.SessionState.Path.GetUnresolvedProviderPathFromPSPath($Output)) }
if ($Resume) { $options += "--resume" }
Push-Location (Join-Path $PSScriptRoot "../..")
try {
    & $Python @options
    $code = $LASTEXITCODE
} finally {
    Pop-Location
}
exit $code
