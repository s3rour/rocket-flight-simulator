# Run the console in isolation so tests never replace the user's telemetry.
$engine = Join-Path $PSScriptRoot 'engine.exe'
$work = New-Item -ItemType Directory -Path (Join-Path ([IO.Path]::GetTempPath()) ([guid]::NewGuid()))
Push-Location $work.FullName
try {
    $invalid = @{
        '0 30' = 'Time step'
        '-1 30' = 'Time step'
        'nan 30' = 'Time step'
        'inf 30' = 'Time step'
        '1 0.5' = 'duration'
        '1 nan' = 'duration'
        '1 inf' = 'duration'
        '1 500000.5' = '500,000'
        '1 500001' = '500,000'
        '1 1e20' = '500,000'
        '1e-100 1e300' = '500,000'
    }
    foreach ($timing in $invalid.Keys) {
        "8 2 200 0.5 0.01 $timing" | & $engine 2> error.txt | Out-Null
        if ($LASTEXITCODE -ne 1 -or (Get-Content error.txt -Raw) -notmatch $invalid[$timing] -or (Test-Path flight_data.csv)) {
            throw "Expected rejection before CSV creation for $timing"
        }
    }
    foreach ($timing in '1 1', '1 2.5', '0.01 5000') {
        "8 2 200 0.5 0.01 $timing" | & $engine | Out-Null
        if ($LASTEXITCODE -ne 0) { throw "Expected success for $timing" }
        $rows = @(Import-Csv flight_data.csv)
        if ($rows.Count -ne @{'1 1'=1; '1 2.5'=2; '0.01 5000'=1907}[$timing]) {
            throw "Unexpected sample count for $timing"
        }
    }
    Write-Output '14 iteration checks passed.'
} finally {
    Pop-Location
    Remove-Item -LiteralPath $work.FullName -Recurse -Force
}
