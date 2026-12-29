param(
    [ValidateSet("list", "recommend", "doctor")][string]$Action = "recommend",
    [string]$Task = "",
    [string]$Project = "",
    [string[]]$Roots = @(),
    [switch]$Live,
    [switch]$Json,
    [string[]]$SessionPaths = @(),
    [switch]$Explain,
    [switch]$Verbose
)
$ErrorActionPreference = "Stop"
$arguments = @("-B", "-X", "utf8", (Join-Path $PSScriptRoot 'router.py'), $Action)
if ($Task) { $arguments += @('--task', $Task) }
if ($Project) { $arguments += @('--project', $Project) }
foreach ($root in $Roots) { $arguments += @('--root', $root) }
foreach ($item in $SessionPaths) { $arguments += @('--visible-path', $item) }
if ($Live) { $arguments += '--live' }
if ($Json) { $arguments += '--json' }
if ($Explain) { $arguments += '--explain' }
if ($Verbose) { $arguments += '--verbose' }
& python @arguments
exit $LASTEXITCODE
