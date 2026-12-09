# One-time git setup for the three SolanaScope project repositories on drive I:\
# Usage (PowerShell):  powershell -ExecutionPolicy Bypass -File I:\CoinGeckoHack\scripts\setup-repos.ps1
# Requires: git, and push access to github.com/NIkOS-0 (Git Credential Manager will prompt on first push).

param([string]$ObjectFormat = "sha256")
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
        $imported = $false
        if (Test-Path ".git") {
            $fmt = (git rev-parse --show-object-format 2>$null)
            if ($fmt -ne $ObjectFormat) {
                throw "$($r.Path)\.git uses $fmt but the GitHub repositories are $ObjectFormat. Nothing is published yet: delete it (Remove-Item -Recurse -Force .git) and run this script again."
            }
        }
        if (-not (Test-Path ".git")) {
            # The three GitHub repositories were created as SHA-256 (checked with `git ls-remote`, object-format=sha256);
            # local repos must use the same object format or push fails with "does not support this repository's hash algorithm".
            Invoke-Git init -b main --object-format=$ObjectFormat
            $bundle = Join-Path $r.Path "sol-core.bundle"
            if (Test-Path $bundle) {
                # Import the prepared history (commits + tags) without touching the working tree.
                Invoke-Git fetch $bundle "refs/heads/main:refs/remotes/bundle/main" "refs/tags/*:refs/tags/*"
                Invoke-Git reset --mixed refs/remotes/bundle/main
                $imported = $true
                Write-Host "Imported history from sol-core.bundle" -ForegroundColor Green
            }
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
            $msg = if ($imported) { "chore: add locally recorded fixtures and labels" } else { "chore: initial project scaffold (README, AGENTS guide, spec, gitignore, license)" }
            Invoke-Git commit -m $msg `
                -m "Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>" `
                -m "Claude-Session: https://claude.ai/code/session_01Y7JdcLJbwLomeNzrFxHLhw"
        } else {
            Write-Host "Nothing new to commit."
        }

        Invoke-Git push -u origin main
        if (@(git tag).Count -gt 0) { Invoke-Git push origin --tags }
        Write-Host "Tracked files:" -ForegroundColor Green
        git ls-files
    }
    finally {
        Pop-Location
    }
}

Write-Host ""
Write-Host "Done. Check on GitHub that .agents/, skills-lock.json and docs/superpowers/plans/ are NOT in any repository." -ForegroundColor Green
