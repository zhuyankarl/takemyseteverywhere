$py = "$env:USERPROFILE\AppData\Local\Programs\Python\Python312\python.exe"
$logFile = "d:\codework\takemyseteverywhere\_pull_log.txt"
Write-Host "Starting cloud pull at $(Get-Date)..."
& $py -m takemyset.cli.main cloud pull --yes 2>&1 | Tee-Object -FilePath $logFile
Write-Host "`nCompleted at $(Get-Date)"
Write-Host "PULL_DONE"
