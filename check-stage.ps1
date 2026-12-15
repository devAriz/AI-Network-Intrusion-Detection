param(
    [Parameter(Mandatory)][ValidateRange(2, 5)][int]$Stage,
    [Parameter(Mandatory)][string]$RunDirectory
)

$ErrorActionPreference = 'Stop'
$python = Join-Path $PSScriptRoot '.venv\Scripts\python.exe'
if ($Stage -eq 2 -and !(Test-Path -LiteralPath $python)) { $python = 'python' }
$prepared = 'data/prepared/nsl_kdd_train.csv'

function Invoke-PythonCheck([string[]]$Arguments, [int]$ExpectedExit = 0) {
    $output = & $python @Arguments
    if ($LASTEXITCODE -ne $ExpectedExit) {
        throw "python $Arguments exited $LASTEXITCODE (expected $ExpectedExit). $output"
    }
    $output
}

Push-Location -LiteralPath $PSScriptRoot
try {
    switch ($Stage) {
        2 {
            $fixture = Join-Path $RunDirectory 'padded-header.csv'
            (Get-Content data/practice_traffic.csv) -replace 'bytes_sent', ' bytes_sent ' |
                Set-Content -LiteralPath $fixture -Encoding ascii
            foreach ($file in @('data/practice_traffic.csv', $fixture)) {
                $preview = Invoke-PythonCheck @('check_csv.py', $file)
                $values = foreach ($line in $preview) {
                    if ($line -match '^\s+[^|]+\|\s*(\d+)\s*\|') { $Matches[1] }
                }
                if (($values -join ',') -ne '320,850,60' -or $preview -notcontains 'Number of data rows: 7') {
                    throw "Unexpected preview for $file. $preview"
                }
            }
            $invalid = Invoke-PythonCheck @('check_csv.py', 'data/practice_missing_column.csv') 1
            if (!($invalid -match "Required column 'bytes_received' is missing")) { throw "Unexpected error: $invalid" }
            $preview = Invoke-PythonCheck @('check_csv.py', $prepared)
            if ($preview -notcontains 'Number of data rows: 125973') { throw "Unexpected prepared dataset count. $preview" }
            $repeat = Join-Path $RunDirectory 'prepared-check.csv'
            Invoke-PythonCheck @('prepare_data.py', 'data/raw/KDDTrain+.txt', $repeat)
            if ((Get-FileHash $repeat).Hash -ne (Get-FileHash $prepared).Hash) {
                throw 'Fresh preparation differs from the saved dataset.'
            }
            'Preview values, missing-column error and 125973 prepared records verified.'
        }
        3 {
            Invoke-PythonCheck @('verify_stage3.py', $prepared, 'artifacts/stage3')
            $repeat = Join-Path $RunDirectory 'training-check'
            Invoke-PythonCheck @('train_model.py', $prepared, $repeat, '--seed', '42')
            $freshPredictions = Join-Path $repeat 'heldout_predictions.csv'
            if ((Get-FileHash $freshPredictions).Hash -ne (Get-FileHash 'artifacts/stage3/heldout_predictions.csv').Hash) {
                throw 'Retraining with seed 42 produced different held-out predictions.'
            }
            'Seeded training reproduced the saved held-out predictions.'
        }
        4 {
            $example = 'data/example_unlabeled.csv'
            $outputFile = Join-Path $RunDirectory 'prediction-check.csv'
            Invoke-PythonCheck @('predict_csv.py', $example, $outputFile)
            $rows = @(Import-Csv -LiteralPath $outputFile)
            $inputs = @(Import-Csv -LiteralPath $example)
            if ($rows.Count -ne 7 -or $inputs.Count -ne $rows.Count -or
                @($rows | Where-Object prediction -ceq 'Normal').Count -ne 3 -or
                @($rows | Where-Object prediction -ceq 'Suspicious').Count -ne 4) {
                throw 'Expected seven predictions, three Normal and four Suspicious.'
            }
            $columns = $inputs[0].PSObject.Properties.Name
            if (($rows[0].PSObject.Properties.Name -join ',') -cne (($columns + 'prediction') -join ',')) {
                throw 'Unexpected prediction output columns.'
            }
            for ($index = 0; $index -lt $inputs.Count; $index++) {
                foreach ($column in $columns) {
                    if ($rows[$index].$column -cne $inputs[$index].$column) { throw "Changed $column at row $index." }
                }
            }
            'Prediction counts, columns and row order verified.'
        }
        5 {
            $smoke = @'
from streamlit.testing.v1 import AppTest
app = AppTest.from_file("app.py", default_timeout=60).run()
assert not app.exception, list(app.exception)
demo = next((b for b in app.button if b.label == "Load Demo Data"), None)
if demo is not None:
    demo.click().run()
else:
    next(c for c in app.checkbox if "example" in c.label.lower()).check().run()
assert not app.exception and not app.error, (list(app.exception), list(app.error))
metrics = {m.label: m.value for m in app.metric}
assert metrics.get("Analyzed records", metrics.get("Records")) == "7", metrics
assert metrics.get("Flagged Suspicious", metrics.get("Suspicious")) == "4", metrics
assert metrics.get("Normal") == "3", metrics
print("Dashboard example verified: seven records, four Suspicious, three Normal.")
'@
            $smoke | & $python -
            if ($LASTEXITCODE -ne 0) { throw 'Streamlit prediction smoke check failed.' }
        }
    }
} finally {
    Pop-Location
}
