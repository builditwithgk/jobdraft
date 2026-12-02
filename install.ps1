# jobdraft installer for Windows. Read it before running it; it is short.
#
#   powershell -ExecutionPolicy ByPass -c "irm https://github.com/builditwithgk/jobdraft/releases/latest/download/install.ps1 | iex"
#
# It installs uv (if missing), installs jobdraft with it (uv fetches Python if
# needed), adds a Start menu shortcut and starts the app. Run it again to update.
# No administrator rights are used.
#
# Optional environment variables:
#   JOBDRAFT_VERSION   install this version, e.g. 0.1.0
#   JOBDRAFT_PACKAGE   install this package file or address instead
#   JOBDRAFT_NO_START  set to 1 to install without starting

& {
    $ErrorActionPreference = 'Stop'

    function Find-Uv {
        $found = Get-Command uv -ErrorAction SilentlyContinue
        if ($found) { return $found.Source }
        $local = Join-Path $HOME '.local\bin\uv.exe'
        if (Test-Path $local) { return $local }
        return $null
    }

    if (Get-Process -Name jobdraft -ErrorAction SilentlyContinue) {
        throw 'jobdraft is running. Close its window, then run this again.'
    }

    $uv = Find-Uv
    if (-not $uv) {
        Write-Host '== Installing uv (from astral.sh)'
        powershell -NoProfile -ExecutionPolicy ByPass -Command "irm https://astral.sh/uv/install.ps1 | iex"
        $uv = Find-Uv
        if (-not $uv) { throw 'uv could not be installed. See https://docs.astral.sh/uv/' }
    }

    $package = 'jobdraft'
    if ($env:JOBDRAFT_VERSION) { $package = "jobdraft==$($env:JOBDRAFT_VERSION)" }
    if ($env:JOBDRAFT_PACKAGE) { $package = $env:JOBDRAFT_PACKAGE }

    Write-Host '== Installing jobdraft'
    # uv reports progress on stderr, which must not count as a failure.
    $ErrorActionPreference = 'Continue'
    & $uv tool install --force --upgrade $package
    if ($LASTEXITCODE -ne 0) { throw 'The installation failed. The message above says why.' }

    $bin = (& $uv tool dir --bin | Select-Object -First 1).Trim()
    $app = Join-Path $bin 'jobdraft.exe'
    if (-not (Test-Path $app)) { throw "jobdraft was installed but $app was not found." }
    # So that `jobdraft` works in new terminals. Not fatal if it cannot be done.
    & $uv tool update-shell 2>$null | Out-Null
    $ErrorActionPreference = 'Stop'

    try {
        $menu = [Environment]::GetFolderPath('Programs')
        $link = (New-Object -ComObject WScript.Shell).CreateShortcut((Join-Path $menu 'jobdraft.lnk'))
        $link.TargetPath = $app
        $link.Description = 'Paste a job. Get an honest draft in Gmail.'
        $link.Save()
        Write-Host '== Added "jobdraft" to the Start menu'
    } catch {
        Write-Host "No shortcut was made. Start it with: $app"
    }

    Write-Host ''
    Write-Host 'Every day: start it from the Start menu (jobdraft) or type  jobdraft  in a terminal.'
    Write-Host 'To stop it, close its window or press Ctrl+C. Your work is saved as you go.'
    if ($env:JOBDRAFT_NO_START -eq '1') {
        Write-Host "Installed. Start it with: $app"
    } else {
        Write-Host '== Starting jobdraft. It opens in your browser; keep its window open while you use it.'
        Start-Process -FilePath $app
    }
}
