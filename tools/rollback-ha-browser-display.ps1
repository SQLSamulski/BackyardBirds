param(
    [Parameter(Mandatory=$true)][string]$HaConfig,
    [Parameter(Mandatory=$true)][string]$Backup,
    [switch]$Apply
)
$ErrorActionPreference = 'Stop'
$configRoot = (Resolve-Path -LiteralPath $HaConfig).Path.TrimEnd('\')
$backupRoot = (Resolve-Path -LiteralPath $Backup).Path.TrimEnd('\')
$allowedBackupRoot = [IO.Path]::GetFullPath((Join-Path $configRoot 'backups')).TrimEnd('\') + '\'
if (-not $backupRoot.StartsWith($allowedBackupRoot, [StringComparison]::OrdinalIgnoreCase) -or
    -not ([IO.Path]::GetFileName($backupRoot).StartsWith('bird-display-'))) {
    throw 'Use the exact bird-display backup directory under this HA config root.'
}
if (-not (Test-Path -LiteralPath (Join-Path $backupRoot 'scripts.yaml'))) {
    throw 'Backup is missing scripts.yaml; no changes made.'
}
$files = @{
    'scripts.yaml' = 'scripts.yaml'
    'music_room_display_music.yaml' = 'packages/music_room_display_music.yaml'
    'secrets.yaml' = 'packages/secrets.yaml'
    'field_guide_browser_preview.yaml' = 'packages/field_guide_browser_preview.yaml'
    'field_guide_browser_displays.yaml' = 'packages/field_guide_browser_displays.yaml'
}
if (-not $Apply) { Write-Output 'Validated rollback paths. Use -Apply to restore backed-up files.'; return }
foreach ($name in $files.Keys) {
    $sourceFile = Join-Path $backupRoot $name
    if (Test-Path -LiteralPath $sourceFile) {
        Copy-Item -LiteralPath $sourceFile -Destination (Join-Path $configRoot $files[$name])
    }
}
$productionPackage = Join-Path $configRoot 'packages/field_guide_browser_displays.yaml'
if (-not (Test-Path -LiteralPath (Join-Path $backupRoot 'field_guide_browser_displays.yaml')) -and
    (Test-Path -LiteralPath $productionPackage)) {
    Remove-Item -LiteralPath $productionPackage
}
Write-Output 'HA files restored. Validate configuration and reload the affected integrations.'
