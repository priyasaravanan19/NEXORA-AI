$ErrorActionPreference = "Stop"

$repoRoot = (Resolve-Path (Join-Path $PSScriptRoot "..\..")).Path
$backendDir = Join-Path $repoRoot "backend"
$tmpDir = Join-Path $repoRoot ".tmp-fe-tests"
New-Item -ItemType Directory -Force -Path $tmpDir | Out-Null

$beOut = Join-Path $tmpDir "backend.out.log"
$beErr = Join-Path $tmpDir "backend.err.log"
$feOut = Join-Path $tmpDir "frontend.out.log"
$feErr = Join-Path $tmpDir "frontend.err.log"

$beProc = $null
$feProc = $null
$exitCode = 1

try {
    Push-Location $repoRoot
    & npx tsc --module commonjs --moduleResolution node --rootDir src --target es2022 --esModuleInterop --outDir .tmp-fe-tests src/lib/types.ts src/lib/apiClient.ts
    if ($LASTEXITCODE -ne 0) {
        throw "TypeScript helper compilation failed."
    }

    $pythonExe = Join-Path $backendDir "venv\Scripts\python.exe"
    $beCmd = Join-Path $tmpDir "start_be.cmd"
    Set-Content -Path $beCmd -Value "@echo off`r`n`"$pythonExe`" -m uvicorn app.main:app --host 127.0.0.1 --port 8000" -Encoding Ascii
    $beProc = Start-Process -FilePath "cmd.exe" `
        -ArgumentList "/c", "`"$beCmd`"" `
        -WorkingDirectory $backendDir `
        -RedirectStandardOutput $beOut `
        -RedirectStandardError $beErr `
        -PassThru

    $nextBin = Join-Path $repoRoot "node_modules\next\dist\bin\next"
    $feCmd = Join-Path $tmpDir "start_fe.cmd"
    Set-Content -Path $feCmd -Value "@echo off`r`nnode `"$nextBin`" start -H 127.0.0.1 -p 3000" -Encoding Ascii
    $feProc = Start-Process -FilePath "cmd.exe" `
        -ArgumentList "/c", "`"$feCmd`"" `
        -WorkingDirectory $repoRoot `
        -RedirectStandardOutput $feOut `
        -RedirectStandardError $feErr `
        -PassThru

    $beReady = $false
    $feReady = $false
    for ($i = 0; $i -lt 45; $i++) {
        if ($beProc.HasExited) {
            throw "Backend exited prematurely. Log:`n$(Get-Content $beErr -ErrorAction SilentlyContinue | Out-String)"
        }
        if ($feProc.HasExited) {
            throw "Frontend exited prematurely. Log:`n$(Get-Content $feErr -ErrorAction SilentlyContinue | Out-String)"
        }

        if (-not $beReady) {
            try {
                $r = Invoke-WebRequest -UseBasicParsing -Uri "http://127.0.0.1:8000/api/health?check_db=true" -TimeoutSec 3
                if ($r.StatusCode -eq 200) { $beReady = $true }
            } catch {}
        }
        if (-not $feReady) {
            try {
                $r2 = Invoke-WebRequest -UseBasicParsing -Uri "http://127.0.0.1:3000/login" -TimeoutSec 3
                if ($r2.StatusCode -eq 200) { $feReady = $true }
            } catch {}
        }

        if ($beReady -and $feReady) { break }
        Start-Sleep -Seconds 1
    }

    if (-not ($beReady -and $feReady)) {
        throw "Servers did not become ready in time (beReady=$beReady, feReady=$feReady)."
    }

    & node --test tests/frontend/live_fullstack.test.mjs
    $exitCode = $LASTEXITCODE
}
finally {
    if ($beProc -and -not $beProc.HasExited) {
        & taskkill /PID $beProc.Id /T /F | Out-Null
    }
    if ($feProc -and -not $feProc.HasExited) {
        & taskkill /PID $feProc.Id /T /F | Out-Null
    }
    Pop-Location -ErrorAction SilentlyContinue
}

exit $exitCode
