<#
.SYNOPSIS
  Build the three ProofCV release assets from a committed git ref.

.DESCRIPTION
  Produces, into an output directory OUTSIDE the repo working tree:
    proofcv-agent.zip   full source tree at the ref, prefix ProofCV/
    proofcv-skill.zip   the skills/proofcv folder (contains proofcv/SKILL.md)
    ProofCV-guided.md   exact bytes of skills/proofcv/SKILL.md at the ref

  It then runs `python -m zipfile -l` on both zips and asserts that
  ProofCV-guided.md is byte-identical to the ref's skills/proofcv/SKILL.md.

  Assets are built from COMMITTED content (git archive / git show), never
  from the dirty working tree. The default ref is HEAD so the script is
  runnable before a release exists; for a real release substitute a
  reviewed, signed release tag (e.g. -Tag vX.Y.Z) after owner approval.

.PARAMETER Tag
  Git ref to archive. Default: HEAD. Use a reviewed release tag for a real release.

.PARAMETER OutDir
  Output directory, kept outside the tracked tree. Default: .private/release
  (.private is gitignored). $env:TEMP\proofcv-release is also a safe choice.

.EXAMPLE
  pwsh scripts/build_release_assets.ps1
  pwsh scripts/build_release_assets.ps1 -Tag v0.3.0 -OutDir $env:TEMP\proofcv-release
#>
[CmdletBinding()]
param(
    [string]$Tag = "HEAD",
    [string]$OutDir = (Join-Path $PSScriptRoot "..\.private\release")
)

$ErrorActionPreference = "Stop"

# Resolve the repository root (script lives in scripts/).
$RepoRoot = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path
Push-Location $RepoRoot
try {
    if (-not (Test-Path (Join-Path $RepoRoot ".git"))) {
        throw "Not a git repository: $RepoRoot"
    }

    # Confirm the ref and the skill file both exist at that ref before building.
    git rev-parse --verify --quiet "$Tag^{commit}" | Out-Null
    if ($LASTEXITCODE -ne 0) { throw "Git ref not found: $Tag" }
    git cat-file -e "${Tag}:skills/proofcv/SKILL.md" 2>$null
    if ($LASTEXITCODE -ne 0) { throw "skills/proofcv/SKILL.md not present at ref $Tag" }

    New-Item -ItemType Directory -Force -Path $OutDir | Out-Null
    $OutDir = (Resolve-Path $OutDir).Path
    # Guard: refuse to write assets inside the tracked working tree.
    if ($OutDir.StartsWith((Join-Path $RepoRoot "src")) -or
        ($OutDir -eq $RepoRoot)) {
        throw "Refusing to write assets into the tracked tree: $OutDir"
    }

    $agentZip = Join-Path $OutDir "proofcv-agent.zip"
    $skillZip = Join-Path $OutDir "proofcv-skill.zip"
    $guidedMd = Join-Path $OutDir "ProofCV-guided.md"

    Write-Host "Ref:     $Tag"
    Write-Host "Out dir: $OutDir`n"

    # 1. Full source tree at the ref, prefixed ProofCV/.
    #    git archive writes committed content only; -o keeps bytes binary-safe.
    git archive --format=zip --prefix=ProofCV/ -o $agentZip $Tag
    if ($LASTEXITCODE -ne 0) { throw "git archive (agent) failed" }

    # 2. The skills/proofcv folder as its own zip (entries under proofcv/).
    git archive --format=zip -o $skillZip "${Tag}:skills" proofcv
    if ($LASTEXITCODE -ne 0) { throw "git archive (skill) failed" }

    # 3. Exact bytes of SKILL.md at the ref. Capture git's raw stdout byte
    #    stream straight to the file, bypassing PowerShell text re-encoding
    #    or an appended newline (binary-safe).
    $psi = New-Object System.Diagnostics.ProcessStartInfo
    $psi.FileName = "git"
    $psi.Arguments = "show ${Tag}:skills/proofcv/SKILL.md"
    $psi.RedirectStandardOutput = $true
    $psi.UseShellExecute = $false
    $psi.WorkingDirectory = $RepoRoot
    $proc = [System.Diagnostics.Process]::Start($psi)
    $bytes = [System.IO.MemoryStream]::new()
    $proc.StandardOutput.BaseStream.CopyTo($bytes)
    $proc.WaitForExit()
    if ($proc.ExitCode -ne 0) { throw "git show (guided md) failed" }
    [System.IO.File]::WriteAllBytes($guidedMd, $bytes.ToArray())

    Write-Host "`n=== proofcv-agent.zip listing ==="
    python -m zipfile -l $agentZip
    if ($LASTEXITCODE -ne 0) { throw "zipfile -l failed for agent zip" }

    Write-Host "`n=== proofcv-skill.zip listing ==="
    python -m zipfile -l $skillZip
    if ($LASTEXITCODE -ne 0) { throw "zipfile -l failed for skill zip" }

    # Assert: ProofCV-guided.md bytes == the ref's SKILL.md bytes.
    $tmp = New-TemporaryFile
    $psi2 = New-Object System.Diagnostics.ProcessStartInfo
    $psi2.FileName = "git"
    $psi2.Arguments = "show ${Tag}:skills/proofcv/SKILL.md"
    $psi2.RedirectStandardOutput = $true
    $psi2.UseShellExecute = $false
    $psi2.WorkingDirectory = $RepoRoot
    $proc2 = [System.Diagnostics.Process]::Start($psi2)
    $ms2 = [System.IO.MemoryStream]::new()
    $proc2.StandardOutput.BaseStream.CopyTo($ms2)
    $proc2.WaitForExit()
    [System.IO.File]::WriteAllBytes($tmp, $ms2.ToArray())

    $a = Get-FileHash -Algorithm SHA256 $guidedMd
    $b = Get-FileHash -Algorithm SHA256 $tmp
    Remove-Item $tmp -Force
    if ($a.Hash -ne $b.Hash) {
        throw "ProofCV-guided.md bytes DO NOT match ${Tag}:skills/proofcv/SKILL.md"
    }

    Write-Host "`nOK  ProofCV-guided.md == ${Tag}:skills/proofcv/SKILL.md (sha256 $($a.Hash.ToLower()))"
    Write-Host "Assets written to: $OutDir"
    Write-Host "  proofcv-agent.zip"
    Write-Host "  proofcv-skill.zip"
    Write-Host "  ProofCV-guided.md"
}
finally {
    Pop-Location
}
