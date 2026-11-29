# Waits until the PC is free (3 GB of memory, no editor, Blender, game of ours and no other program above 2 GB),
# then runs scene 2 with the bot from the start to the title and makes the sheet of frames.
#   wait_and_run_priliv.ps1 -Out <dir> -MaxWaitMin 300
param([string]$Out = 'C:\UnrealScenes\Review\scene2\run\draft2', [int]$MaxWaitMin = 300,
      [string]$Shots = '60,80,114,135,152,166,192,232,300,322,340,383,398,411,416,432,470,520,530,535,536.6,550',
      [string]$Sheet = '60,114,152,166,192,232,300,340,383,398,416,432,470,535,537,550')
$n = 0
while ($n -lt $MaxWaitMin) {
    $free = (Get-CimInstance Win32_OperatingSystem).FreePhysicalMemory / 1MB
    $ours = [bool](Get-Process -ErrorAction SilentlyContinue | Where-Object { $_.ProcessName -match '^(UnrealEditor|blender|Scenes)' -and $_.ProcessName -notmatch 'mcp' })
    $big = Get-Process -ErrorAction SilentlyContinue | Where-Object { $_.WorkingSet64 -gt 2GB -and $_.ProcessName -ne 'Memory Compression' }
    if (-not $ours -and -not $big -and $free -ge 3.0) { break }
    Start-Sleep -Seconds 60; $n++
}
if ($n -ge $MaxWaitMin) { "TIMEOUT after $n min: free {0:N1} GB, big: $($big.ProcessName -join ',')" -f $free; exit 2 }
"free {0:N1} GB after $n min, the run starts" -f $free
$list = ($Shots -split ',') -join ','
powershell -NoProfile -ExecutionPolicy Bypass -Command "& 'C:\UnrealScenes\Project\Scripts\check_priliv.ps1' -Start 0 -Shots $list -Until 558 -TimeoutMin 14 -Out '$Out'"
python -I C:\UnrealScenes\Project\Scripts\scene2\s2_sheet.py $Out (Join-Path $Out 'sheet_draft2.jpg') $Sheet
