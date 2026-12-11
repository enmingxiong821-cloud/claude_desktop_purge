# bootstrap.ps1 — one-click download + install for claude_desktop_purge
#
# Usage (double-click bootstrap.cmd, or from any PowerShell):
#   powershell -NoProfile -ExecutionPolicy Bypass -File bootstrap.ps1
#   powershell -NoProfile -ExecutionPolicy Bypass -File bootstrap.ps1 --dry-run
#   powershell -NoProfile -ExecutionPolicy Bypass -File bootstrap.ps1 --uninstall
#
# One-liner (no clone):
#   powershell -NoProfile -ExecutionPolicy Bypass -Command "iwr https://raw.githubusercontent.com/enmingxiong821-cloud/claude_desktop_purge/main/bootstrap.ps1 -UseBasicParsing | iex"
#
# Install root is stable across runs so uninstall/update can find prior state:
#   %LOCALAPPDATA%\ccdp\repo

$ErrorActionPreference = "Stop"
try { [Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12 } catch {}

$RepoUrl = "https://github.com/enmingxiong821-cloud/claude_desktop_purge"
$ZipUrl  = "$RepoUrl/archive/refs/heads/main.zip"
$Root    = Join-Path $env:LOCALAPPDATA "ccdp"
$Repo    = Join-Path $Root "repo"

function Write-Step($msg) { Write-Host "[*] $msg" -ForegroundColor Cyan }
function Write-Ok($msg)   { Write-Host "[OK] $msg" -ForegroundColor Green }
function Write-Err($msg)  { Write-Host "[X] $msg" -ForegroundColor Red }

function Find-Python {
    $cands = @(
        @{ exe = "py";      pre = @("-3") },
        @{ exe = "python";  pre = @() },
        @{ exe = "python3"; pre = @() }
    )
    foreach ($c in $cands) {
        $cmd = Get-Command $c.exe -ErrorAction SilentlyContinue
        if ($cmd) {
            $p = $cmd.Source
            $all = @()
            $all += $c.pre
            $all += @("-c", "import sys; print(sys.version_info[0])")
            try {
                $v = & $p @all 2>$null
                if ($LASTEXITCODE -eq 0 -and "$v".Trim() -eq "3") {
                    return @{ exe = $p; pre = $c.pre }
                }
            } catch {}
        }
    }
    # Common install locations on clean machines.
    $paths = @(
        (Join-Path $env:LOCALAPPDATA "Programs\Python\Python312\python.exe"),
        (Join-Path $env:LOCALAPPDATA "Programs\Python\Python311\python.exe"),
        (Join-Path $env:LOCALAPPDATA "Programs\Python\Python310\python.exe"),
        "C:\Python312\python.exe",
        "C:\Python311\python.exe"
    )
    foreach ($p in $paths) {
        if (Test-Path $p) { return @{ exe = $p; pre = @() } }
    }
    return $null
}

function Ensure-Python {
    $py = Find-Python
    if ($py) { return $py }

    Write-Step "Python 3 not found; trying winget"
    $wg = Get-Command winget -ErrorAction SilentlyContinue
    if ($wg) {
        try {
            & winget install --id Python.Python.3.12 -e --silent `
                --accept-package-agreements --accept-source-agreements
        } catch {
            Write-Host "[!] winget install failed: $_" -ForegroundColor Yellow
        }
        $py = Find-Python
        if ($py) { return $py }
    }

    Write-Err "Python 3.9+ is required."
    Write-Host "    Install: https://www.python.org/downloads/windows/"
    Write-Host "    Tick 'Add python.exe to PATH', then run this script again."
    return $null
}

# 1) Locate or fetch the repo.
$Here = $PSScriptRoot
if (-not $Here) { $Here = (Get-Location).Path }

if (Test-Path (Join-Path $Here "install.py")) {
    $Repo = $Here
    Write-Ok "using local repo: $Repo"
} else {
    New-Item -ItemType Directory -Force -Path $Root | Out-Null
    $Tmp = Join-Path $Root ("_download_" + [Guid]::NewGuid().ToString("N"))
    $Zip = Join-Path $Tmp "repo.zip"
    New-Item -ItemType Directory -Force -Path $Tmp | Out-Null
    try {
        Write-Step "downloading $ZipUrl"
        $curl = Join-Path $env:SystemRoot "System32\curl.exe"
        if (Test-Path $curl) {
            & $curl -L --fail --retry 3 --connect-timeout 20 -o $Zip $ZipUrl
            if ($LASTEXITCODE -ne 0) { throw "curl exit $LASTEXITCODE" }
        } else {
            # Windows PowerShell 5.1 has no -NoProxy; clear proxy for this request.
            $oldH = $env:HTTP_PROXY; $oldS = $env:HTTPS_PROXY
            try {
                $env:HTTP_PROXY = ""; $env:HTTPS_PROXY = ""
                Invoke-WebRequest -Uri $ZipUrl -OutFile $Zip -UseBasicParsing
            } finally {
                $env:HTTP_PROXY = $oldH; $env:HTTPS_PROXY = $oldS
            }
        }
        Write-Step "extracting"
        Expand-Archive -Path $Zip -DestinationPath $Tmp -Force

        $found = Get-ChildItem -Path $Tmp -Filter "install.py" -Recurse -File |
                 Select-Object -First 1
        if (-not $found) { throw "install.py not found in the downloaded archive" }
        $Src = $found.Directory.FullName

        New-Item -ItemType Directory -Force -Path $Repo | Out-Null
        # Merge, do not wipe: state/ (original gateway URL, logs) must survive updates.
        Get-ChildItem -Path $Src -Force | ForEach-Object {
            Copy-Item -Path $_.FullName -Destination $Repo -Recurse -Force
        }
        Write-Ok "repo ready: $Repo"
    } catch {
        Write-Err "download failed: $_"
        Write-Host "    Manual fallback: git clone $RepoUrl"
        exit 1
    } finally {
        try { Remove-Item -Path $Tmp -Recurse -Force -ErrorAction SilentlyContinue } catch {}
    }
}

# 2) Python.
$py = Ensure-Python
if (-not $py) { exit 2 }

# 3) Run the installer in the repo.
Write-Step "running install.py $args"
Push-Location $Repo
try {
    $all = @()
    $all += $py.pre
    $all += @("-X", "utf8", "install.py")
    $all += $args
    & $py.exe @all
    $rc = $LASTEXITCODE
} finally {
    Pop-Location
}

if ($rc -ne 0) {
    Write-Err "install.py exit code $rc"
    exit $rc
}
Write-Ok "done"