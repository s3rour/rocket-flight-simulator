$ErrorActionPreference = 'Stop'
Push-Location $PSScriptRoot
try {
    g++ -std=c++11 -O2 -static -s main.cpp Rocket.cpp -o engine.exe
    if ($LASTEXITCODE) { throw 'Engine build failed' }

    .\.venv\Scripts\python.exe -m PyInstaller --noconfirm --onefile --windowed --noupx `
        --name main --specpath build --collect-data customtkinter `
        --add-binary "$PSScriptRoot\engine.exe;." dashboard.py
    if ($LASTEXITCODE) { throw 'Packaging failed' }

    $test = Start-Process -FilePath "$PSScriptRoot\dist\main.exe" -ArgumentList '--smoke-test' `
        -WindowStyle Hidden -Wait -PassThru
    if ($test.ExitCode -ne 0) { throw 'Packaged dashboard failed its default flight' }
    Copy-Item -LiteralPath .\dist\main.exe -Destination .\main.exe -Force
    Write-Output 'Test passed. Share main.exe.'
} finally {
    Pop-Location
}
