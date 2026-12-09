# One-time git setup for the three SolanaScope project repositories on drive I:\
# Usage (PowerShell):  powershell -ExecutionPolicy Bypass -File I:\CoinGeckoHack\scripts\setup-repos.ps1
# Requires: git, and push access to github.com/NIkOS-0 (Git Credential Manager will prompt on first push).

$ErrorActionPreference = "Stop"

$repos = @(
    @{ Path = "I:\CoinGeckoHack"; Url = "https://github.com/NIkOS-0/sol-core.git" },
    @{ Path = "I:\SolanaScope";   Url = "https://github.com/NIkOS-0/SolanaScope.git" },
    @{ Path = "I:\SolanaSerf";    Url = "https://github.com/NIkOS-0/SolanaSerf.git" }
)

# Paths that must never be published
$forbidden = '^(\.agents/|skills-lock\.json$|docs/superpowers/plans/|\.env$|.*\.(keystore|jks|sqlite)$)'
# Secret-looking content
$secretPattern = 'CG-[A-Za-z0-9]{10,}|sk-or-[A-Za-z0-9-]{10,}|x-cg-pro-api-key\s*[:=]\s*[A-Za-z0-9]'

function Invoke-Git {
    param([Parameter(ValueFromRemainingArguments = $true)] [string[]] $GitArgs)
    & git @GitArgs
    if ($LASTEXITCODE -ne 0) { throw "git $($GitArgs -join ' ') failed with exit code $LASTEXITCODE" }
}

foreach ($r in $repos) {
    Write-Host ""
    Write-Host "== $($r.Path) -> $($r.Url)" -ForegroundColor Cyan
    if (-not (Test-Path $r.Path)) { throw "Folder not found: $($r.Path)" }
    Push-Location $r.Path
    try {
        if (-not (Test-Path ".git")) {
            Invoke-Git init -b main
        }

        $remotes = @(git remote)
        if ($remotes -contains "origin") { Invoke-Git remote set-url origin $r.Url }
        else { Invoke-Git remote add origin $r.Url }

        Invoke-Git add -A

        $staged = @(git diff --cached --name-only)
        $leaks = $staged | Where-Object { $_ -match $forbidden }
        if ($leaks) {
            Invoke-Git reset
            throw "Refusing to commit ignored/secret paths:`n$($leaks -join "`n")"
        }

        $secretHits = git diff --cached | Select-String -Pattern $secretPattern
        if ($secretHits) {
            Invoke-Git reset
            throw "Refusing to commit: secret-looking content found:`n$($secretHits -join "`n")"
        }

        git diff --cached --quiet
        if ($LASTEXITCODE -ne 0) {
            Invoke-Git commit -m "chore: initial project scaffold (README, AGENTS guide, spec, gitignore, license)" `
                -m "Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>" `
                -m "Claude-Session: https://claude.ai/code/session_01Y7JdcLJbwLomeNzrFxHLhw"
        } else {
            Write-Host "Nothing new to commit."
        }

        Invoke-Git push -u origin main
        Write-Host "Tracked files:" -ForegroundColor Green
        git ls-files
    }
    finally {
        Pop-Location
    }
}

Write-Host ""
Write-Host "Done. Check on GitHub that .agents/, skills-lock.json and docs/superpowers/plans/ are NOT in any repository." -ForegroundColor Green
