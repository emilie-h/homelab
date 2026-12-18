# Writes the list of installed applications next to the documents, so it is part of the backup.
# Run as a Backrest "before snapshot" hook.
$out = Join-Path ([Environment]::GetFolderPath('MyDocuments')) 'pc-inventory'
New-Item -ItemType Directory -Force $out | Out-Null
winget export -o (Join-Path $out 'winget-apps.json') --accept-source-agreements | Out-Null
# winget export only lists apps it can reinstall: keep a full list too.
winget list --accept-source-agreements | Out-File -Encoding utf8 (Join-Path $out 'all-apps.txt')
if (Get-Command wsl -ErrorAction SilentlyContinue) {
    wsl -e sh -c 'apt-mark showmanual 2>/dev/null' | Out-File -Encoding utf8 (Join-Path $out 'wsl-apt.txt')
}
