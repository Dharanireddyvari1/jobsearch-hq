# One-time setup for jobsearch-hq on Windows (PowerShell). Safe to run again: it never overwrites your files.
# Run from the repo folder:  powershell -ExecutionPolicy Bypass -File .\setup.ps1
$ErrorActionPreference = "Stop"
Set-Location $PSScriptRoot

function Copy-Once($from, $to) {
    if (Test-Path $to) { Write-Host "keep    $to (already yours)" }
    else { Copy-Item $from $to; Write-Host "created $to from $from" }
}

Write-Host "== checks"
$py = $null
foreach ($c in @("python3", "python", "py")) {
    $cmd = Get-Command $c -ErrorAction SilentlyContinue
    if ($cmd -and $cmd.Source -notlike "*WindowsApps*") {
        $ok = & $c -c "import sys; print(1 if sys.version_info >= (3, 9) else 0)" 2>$null
        if ($ok -eq "1") { $py = $c; break }
    }
}
if (-not $py) {
    Write-Host "Python 3.9+ not found. Install it from https://www.python.org/downloads/ and tick 'Add python.exe to PATH', then run this again."
    exit 1
}
Write-Host "ok      $(& $py --version) (command: $py)"
if (Get-Command curl.exe -ErrorAction SilentlyContinue) { Write-Host "ok      curl" } else { Write-Host "warn    curl missing: H-1B lookups will not work" }
if (Get-Command git -ErrorAction SilentlyContinue) { Write-Host "ok      git" } else { Write-Host "warn    git missing: GitHub and portfolio sync will not work" }
if (Get-Command gh -ErrorAction SilentlyContinue) { Write-Host "ok      gh" } else { Write-Host "info    gh (GitHub CLI) not found: optional, used for repo descriptions" }
if (Get-Command claude -ErrorAction SilentlyContinue) { Write-Host "ok      claude (Claude Code CLI)" } else { Write-Host "info    Claude Code CLI not found: use the desktop app, or install from https://claude.com/claude-code" }

Write-Host "== your private files (all in .gitignore)"
Copy-Once "CLAUDE.example.md" "CLAUDE.md"
Copy-Once "profile.example.md" "profile.md"
Copy-Once "config\rules.example.json" "config\rules.json"
foreach ($d in @("resume\builds", "runs\board_scans", "handoff", "data")) { New-Item -ItemType Directory -Force -Path $d | Out-Null }
$utf8 = New-Object System.Text.UTF8Encoding($false)
function New-FileOnce($path, $text) {
    if (-not (Test-Path $path)) { [IO.File]::WriteAllText((Join-Path $PSScriptRoot $path), $text, $utf8); Write-Host "created $path" }
}
New-FileOnce "resume\outcomes.csv" "date,company,req,title,url,status`n"
New-FileOnce "handoff\changes_queue.md" "# Changes queue`n`nItems for MAKE CHANGES (format: docs/CHANGES.md).`n"
New-FileOnce "handoff\changes_log.md" "# Changes log`n`n"

Write-Host "== tool check"
& $py -I tools\joblayers.py -h | Out-Null; Write-Host "ok      tools\joblayers.py"
& $py -c "import json; json.load(open('config/rules.json'))"; Write-Host "ok      config\rules.json is valid JSON"
foreach ($f in @("profile.md", "CLAUDE.md", "config/rules.json", "resume/outcomes.csv")) {
    git check-ignore -q $f 2>$null
    if ($LASTEXITCODE -ne 0) { Write-Host "WARN    $f is NOT ignored by git: do not commit it" }
}
Write-Host "ok      private files are ignored by git"

if ($py -ne "python3") {
    Write-Host ""
    Write-Host "Note: on this computer Python runs as '$py', not 'python3'. The playbooks say 'python3 -I tools/...';"
    Write-Host "      Claude Code will use '$py' instead (add this line to CLAUDE.md: 'On this PC run Python as $py')."
}
Write-Host ""
Write-Host "Next:"
Write-Host "  1. Put your master resume in resume\ (e.g. resume\master.docx) and set its path in config\rules.json 'platforms'."
Write-Host "  2. Fill in profile.md (Skill reality!), CLAUDE.md and config\rules.json, or open Claude Code here and say 'help me fill in my profile from my resume'."
Write-Host "  3. Open Claude Code in this folder and use /resume <job link>, /match <job link>, /changes, or /run."
