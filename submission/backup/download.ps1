$ErrorActionPreference = 'Stop'
$base='/data/aihub_71784/final_1210/backup_latest_1211'
$remote=(ssh swproject "readlink -f $base" | Select-Object -Last 1)
if ($LASTEXITCODE -ne 0 -or $remote -notmatch '^/data/aihub_71784/final_1210/backup_[a-zA-Z0-9]{6}$') { throw 'Start backup on AWS first' }
$dest=Join-Path "$HOME\Downloads" (Split-Path $remote -Leaf)
New-Item -ItemType Directory -Force -Path $dest | Out-Null
Write-Host "Local folder: $dest"
$verified=@{}
while ($true) {
 $lines=@(ssh swproject "cat $remote/STATUS.txt")
 if ($LASTEXITCODE -ne 0 -or !$lines.Count) { throw 'SSH interrupted. Re-run this downloader.' }
 Write-Host $lines[0]
 foreach ($line in $lines) {
  if ($line -notmatch '^READY (0[123]_[a-z]+\.zip) ([0-9]+)$') {continue}
  $name=$Matches[1]
  if ($verified[$name]) {continue}
  $file=Join-Path $dest $name
  scp "swproject:$remote/$name.sha256" "$dest/"
  if ($LASTEXITCODE -ne 0) {throw 'Checksum download failed'}
  $expected=((Get-Content "$file.sha256" -Raw) -split '\s+')[0]
  if (!(Test-Path $file) -or (Get-FileHash $file -Algorithm SHA256).Hash -ne $expected) {
   scp "swproject:$remote/$name" "$file.part"
   if ($LASTEXITCODE -ne 0) {throw 'Transfer interrupted. Re-run this downloader.'}
   if ((Get-FileHash "$file.part" -Algorithm SHA256).Hash -ne $expected) {throw 'SHA256 mismatch'}
   Move-Item -Force "$file.part" $file
  }
  $verified[$name]=$true
  Write-Host "SHA256 verified: $name"
 }
 if ($lines[0] -in @('COMPLETE','CHECK','FAILED')) {break}
 Start-Sleep -Seconds 10
}
scp "swproject:$remote/STATUS.txt" "swproject:$remote/EXCLUSIONS.txt" "swproject:$remote/backup.log" "$dest/"
if ($LASTEXITCODE -ne 0) {throw 'Check AWS backup.log'}
$lines
if ($lines[0] -ne 'COMPLETE' -or $verified.Count -ne 3) {Write-Warning 'Review STATUS.txt and backup.log before shutdown'}
else {Write-Host 'All three project archives verified.'}
explorer.exe $dest
