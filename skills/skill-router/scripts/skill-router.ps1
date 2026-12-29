param(
    [ValidateSet("list", "recommend")][string]$Action = "recommend",
    [string]$Task = "",
    [string]$Project = "",
    [string[]]$Roots = @(),
    [switch]$Live,
    [switch]$Json,
    [string[]]$SessionPaths = @()
)
$ErrorActionPreference = "Stop"
$arguments = @("-B", "-X", "utf8", (Join-Path $PSScriptRoot 'router.py'), $Action)
if ($Task) { $arguments += @('--task', $Task) }
if ($Project) { $arguments += @('--project', $Project) }
foreach ($root in $Roots) { $arguments += @('--root', $root) }
foreach ($item in $SessionPaths) { $arguments += @('--visible-path', $item) }
if ($Live) { $arguments += '--live' }
if ($Json) { $arguments += '--json' }
& python @arguments
exit $LASTEXITCODE
