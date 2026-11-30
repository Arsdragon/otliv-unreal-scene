# Test of the walking part of the packed scene with a bot (no keys or mouse are touched, no sound, the window is placed
# beyond the right edge of the screen and never brought to the front).
#   check_walk.ps1 -Bot follow -Start 108 -Shots 114.5,118,123,131,141,160,183,215,240,318,340,360,378,389,392,396,404 -Out <dir>
# The game writes otliv_log.txt and otliv_shots\s_NNNN.png next to Scenes.exe; they are copied to -Out.
# The run ends when the log says "phase: story-end" and the story clock passes -Until, or after -TimeoutMin.
param([string]$Bot = 'follow', [double]$Start = 108, [double[]]$Shots = @(114.5, 118, 123, 131, 141, 160, 183, 215, 240, 318, 340, 360, 378, 389, 392, 396, 404),
      [double]$Until = 406, [int]$TimeoutMin = 12, [string]$Out = 'C:\UnrealScenes\Review\scene1\walk\exe_follow', [switch]$Sound, [string[]]$Extra = @())
Add-Type -AssemblyName System.Windows.Forms
$root = 'C:\UnrealScenes\Build\Windows'
$log = Join-Path $root 'otliv_log.txt'
$shotDir = Join-Path $root 'otliv_shots'
if (Test-Path $shotDir) { Get-ChildItem $shotDir -Filter 's_*.png' | Remove-Item -Confirm:$false }
if (Test-Path $log) { Remove-Item $log -Confirm:$false }     # the log of the last run would end this run at once
$x = [System.Windows.Forms.Screen]::PrimaryScreen.Bounds.Width + 40
$inv = [System.Globalization.CultureInfo]::InvariantCulture
$shotArg = ($Shots | ForEach-Object { $_.ToString($inv) }) -join ','
$env:HTTP_PROXY = ''; $env:HTTPS_PROXY = ''
$a = @('-windowed', '-ResX=960', '-ResY=540', "-WinX=$x", '-WinY=40', "-OtlivBot=$Bot", "-StoryStart=$($Start.ToString($inv))", "-OtlivShots=$shotArg")
$a += $Extra                                    # e.g. -LookYaw=120 to test the story focus
if (-not $Sound) { $a += '-nosound' }         # silent by default: the owner of the PC may be listening to something
$p = Start-Process (Join-Path $root 'Scenes.exe') -ArgumentList $a -PassThru
$t0 = Get-Date; $done = $false
while (((Get-Date) - $t0).TotalMinutes -lt $TimeoutMin) {
    Start-Sleep -Seconds 5
    if (-not (Get-Process -Name 'Scenes*' -ErrorAction SilentlyContinue)) { Write-Output 'the game is gone'; break }
    if (Test-Path $log) {
        $last = Get-Content $log -Tail 3
        $clock = 0.0
        foreach ($l in $last) { if ($l -match '^\s*[\d.]+\s+([\d.]+)\s') { $clock = [double]::Parse($Matches[1], $inv) } }
        if ($clock -ge $Until) { $done = $true; break }
    }
}
Get-Process -Name 'Scenes*' -ErrorAction SilentlyContinue | Stop-Process -Force
New-Item -ItemType Directory -Force $Out | Out-Null
Copy-Item $log (Join-Path $Out 'otliv_log.txt') -Force
if (Test-Path $shotDir) { Copy-Item (Join-Path $shotDir 's_*.png') $Out -Force }
Write-Output ("finished: {0}, {1:N0} s, frames: {2}" -f $done, ((Get-Date) - $t0).TotalSeconds, (Get-ChildItem $Out -Filter 's_*.png').Count)
