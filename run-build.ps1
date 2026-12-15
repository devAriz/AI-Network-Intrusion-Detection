[CmdletBinding()]
param([switch]$DryRun)

$ErrorActionPreference = 'Stop'
$OutputEncoding = [Text.UTF8Encoding]::new($false)
$project = $PSScriptRoot
$handoff = Join-Path $project 'STAGE_2_HANDOFF.md'
$stages = @(
    'Public dataset preparation and CSV preview regression'
    'Model training and evaluation on held-out labeled records'
    'CSV prediction using the saved model, including unlabeled input'
    'Local Streamlit demo for uploaded recorded CSVs, with a prediction smoke test'
)
$scope = 'Work only on offline analysis of recorded CSV data. Public dataset acquisition is allowed. No live capture, scanning, attack traffic generation, or deployment. Use existing permissions. Report access blockers.'

function Find-Cli($name) {
    $command = Get-Command $name -CommandType Application -ErrorAction SilentlyContinue |
        Select-Object -First 1
    if ($command) { return $command.Source }
    if ($name -eq 'codex') {
        $pattern = Join-Path $env:USERPROFILE '.codex\packages\app-server-daemon\releases\*\bin\codex.exe'
        $bundled = Get-ChildItem -Path $pattern -File -ErrorAction SilentlyContinue |
            Sort-Object LastWriteTime -Descending | Select-Object -First 1
        if ($bundled) { return $bundled.FullName }
    }
}

function Confirm-Cli($name, $path) {
    if (!$path) { throw "Install $name or add its CLI to PATH in VS Code, then retry." }
    $version = & $path --version
    if ($LASTEXITCODE -ne 0) { throw "$name --version failed. Check the CLI in this terminal." }
    Write-Host "$name ($version)  $path"
}

function New-DecisionSchema($decision, $choices, $fields) {
    $properties = [ordered]@{}
    $properties[$decision] = @{type = 'string'; enum = $choices}
    foreach ($field in $fields) { $properties[$field] = @{type = 'string'} }
    return (@{type = 'object'; additionalProperties = $false; properties = $properties
        required = @($decision) + $fields} | ConvertTo-Json -Depth 6 -Compress)
}

function Invoke-Claude($model, $instructions, [switch]$ReadOnly, [string]$Schema) {
    $options = @('--print', '--model', $model)
    if ($Schema) {
        # The legacy Windows native binder strips literal double quotes from argv.
        $mode = Get-Variable PSNativeCommandArgumentPassing -ValueOnly -ErrorAction SilentlyContinue
        if (!$mode -or $mode -eq 'Legacy' -or
            ($mode -eq 'Windows' -and [IO.Path]::GetExtension($claude) -in @('.cmd', '.bat'))) {
            $Schema = $Schema.Replace('"', '\"')
        }
        $options += @('--output-format', 'json', '--json-schema', $Schema)
    } else {
        $options += @('--output-format', 'text')
    }
    if ($ReadOnly) {
        $options += @('--restricted', '--strict-mcp-config', '--disable-slash-commands',
            '--tools', 'Read,Glob,Grep')
    }
    $reply = ($instructions | & $claude @options) -join "`n"
    if ($LASTEXITCODE -ne 0 -or [string]::IsNullOrWhiteSpace($reply)) {
        throw "$model produced no usable reply (exit $LASTEXITCODE). Check CLI access and diagnostics."
    }
    if (!$Schema) { return $reply }
    $envelope = $reply | ConvertFrom-Json
    if ($envelope.is_error -ne $false -or $null -eq $envelope.structured_output) {
        throw "$model produced no successful structured result. CLI result: $($envelope.subtype)"
    }
    return $envelope.structured_output
}

function Get-AstraAdvice($reason, $evidence) {
    Write-Host "Consulting GPT-6.2 Astra for Stage $stage. $reason"
    Confirm-Cli 'Codex' $codex
    $advicePath = Join-Path $run "stage-$stage-astra.md"
    $prompt = @"
$scope
Advise the main runner on Stage $stage. Inspect evidence read-only. Give architectural critique,
edge cases and a step-by-step plan for Sonnet. Implementation belongs to the builder.
Escalation reason: $reason
Stage handoff:
$task
Evidence:
$evidence
"@
    $prompt | & $codex exec --model gpt-6.2-astra --sandbox read-only --skip-git-repo-check --output-last-message $advicePath - | Out-Host
    if ($LASTEXITCODE -ne 0) { throw "Astra consultation failed (exit $LASTEXITCODE)." }
    $advice = Get-Content -Raw -LiteralPath $advicePath -Encoding UTF8
    if ([string]::IsNullOrWhiteSpace($advice)) { throw 'Astra returned empty advice.' }
    return $advice
}

$claude = Find-Cli 'claude'
$codex = Find-Cli 'codex'
$checksPath = Join-Path $project 'check-stage.ps1'
$exploreSchema = New-DecisionSchema route @('READY','ADVISE','SECURITY') @('findings')
$triageSchema = New-DecisionSchema route @('READY','ADVISE','BLOCKED') @('findings')
$reviewSchema = New-DecisionSchema verdict @('PASS','REVISE','BLOCKED','ADVISE') @('tests','findings','next_task')
Write-Host "Project   $project"
Write-Host "Handoff   $handoff"
Write-Host 'Explorer  claude --model haiku (read-only)'
Write-Host 'Builder   claude --model sonnet'
Write-Host 'Checks    check-stage.ps1 after each builder run'
Write-Host 'Reviewer  claude --model opus (read-only) at each major stage handoff'
Write-Host 'Advisor   codex exec --model gpt-6.2-astra --sandbox read-only on escalation'
foreach ($i in 0..3) { Write-Host "Stage $($i + 2)   $($stages[$i])" }
Confirm-Cli 'Claude Code' $claude
foreach ($path in @($handoff, $checksPath)) {
    if (!(Test-Path -LiteralPath $path -PathType Leaf)) { throw "Missing file: $path" }
}
if ($DryRun) {
    if ($codex) { Confirm-Cli 'Codex' $codex } else { Write-Warning 'Codex will be needed for Astra escalations.' }
    Write-Host 'Dry run complete. No agent sessions started.'
    return
}

$run = Join-Path $project ('build-logs\' + (Get-Date -Format 'yyyyMMdd-HHmmss-fffffff'))
$lockPath = Join-Path $project 'build-logs\active.lock'
[void][IO.Directory]::CreateDirectory((Split-Path $lockPath))
$lock = [IO.File]::Open($lockPath, 'OpenOrCreate', 'ReadWrite', 'None')
Push-Location -LiteralPath $project
try {
    [void][IO.Directory]::CreateDirectory($run)
    for ($i = 0; $i -lt $stages.Count; $i++) {
        $stage = $i + 2
        $log = Join-Path $run "stage-$stage.md"
        "# Stage $stage - $($stages[$i])" | Set-Content -LiteralPath $log -Encoding UTF8
        $task = Get-Content -LiteralPath $handoff -Raw -Encoding UTF8
        $discovery = Invoke-Claude haiku @"
$scope
Inspect the files, dependencies and existing checks for this stage. Report file locations,
known causes of observed problems and evidence useful to the builder in findings.
Set route to READY for ordinary work. Use ADVISE for a suspected race, a bug whose cause
remains unknown after investigation, a complex architectural redesign or a high-stakes
performance trade-off. Route security design decisions or unresolved security issues to
SECURITY for Opus triage. Explain the specific concern and evidence.
$task
"@ -ReadOnly -Schema $exploreSchema
        if ($discovery.route -cnotin @('READY','ADVISE','SECURITY') -or
            [string]::IsNullOrWhiteSpace($discovery.findings)) { throw 'Incomplete Haiku exploration.' }
        $exploration = $discovery.findings
        "", "## Haiku exploration", $exploration | Add-Content -LiteralPath $log -Encoding UTF8
        if ($discovery.route -eq 'SECURITY') {
            $discovery = Invoke-Claude opus @"
$scope
Review this security concern from Haiku before implementation. Route to READY with actionable
findings when you can resolve it confidently. Use ADVISE for a security design trade-off or
an issue you cannot resolve confidently. Use BLOCKED for a missing external prerequisite.
Handoff:
$task
Evidence:
$exploration
"@ -ReadOnly -Schema $triageSchema
            if ($discovery.route -cnotin @('READY','ADVISE','BLOCKED') -or
                [string]::IsNullOrWhiteSpace($discovery.findings)) { throw 'Incomplete Opus security triage.' }
            "", "## Opus security triage", $discovery.findings | Add-Content -LiteralPath $log -Encoding UTF8
            $exploration += "`nOpus security triage: $($discovery.findings)"
            if ($discovery.route -eq 'BLOCKED') { throw $discovery.findings }
        }
        $feedback = ''
        $advice = ''
        if ($discovery.route -eq 'ADVISE') {
            $advice = Get-AstraAdvice $discovery.findings $exploration
        }
        $next = if ($stage -lt 5) {
            "On PASS write next_task as a standalone Stage $($stage + 1) handoff: $($stages[$i+1]). Include inputs, outputs and runnable acceptance checks."
        } else { 'This is the final stage. Leave next_task empty.' }

        for ($attempt = 1; $attempt -le 3; $attempt++) {
            Write-Host "Stage $stage, attempt $attempt. Log: $log"
            $report = Invoke-Claude sonnet @"
$scope
Implement only Stage $stage ($($stages[$i])) and preserve existing work. Finish at the
review point. The runner owns progression and escalation. If you encounter a complex
design decision, suspected race or unknown cause, explain the evidence for Opus before
making a speculative change. Report changed files, commands, observed results and blockers.
Handoff ($handoff):
$task
Haiku's exploration:
$exploration
Findings and advice:
$feedback
$advice
"@
            "", "## Attempt $attempt - Sonnet", $report | Add-Content -LiteralPath $log -Encoding UTF8
            $checksPassed = $true
            try {
                $checks = (& $checksPath -Stage $stage -RunDirectory $run) -join "`n"
            } catch {
                $checksPassed = $false
                $checks = "FAILED: $($_.Exception.Message)"
            }
            "", '## Automated checks', $checks | Add-Content -LiteralPath $log -Encoding UTF8
            $review = Invoke-Claude opus @"
$scope
Review this major stage handoff. Inspect actual files including untracked sources and artifacts.
Use the independent check output and identify unverified claims. Audit logic, edge cases and
security. Return ONLY one JSON object with four string fields: verdict, tests, findings, next_task.
Use PASS only with evidence for every acceptance check. Use REVISE for specific fixable gaps;
BLOCKED for missing prerequisites; ADVISE only for unresolved architectural complexity,
high-stakes design trade-offs, unknown root cause after exploration, or a suspected race.
Explain the evidence in findings. Summarize observed checks in tests. $next
Leave next_task empty for any other verdict.
Handoff:
$task
Builder report:
$report
Independent check output:
$checks
"@ -ReadOnly -Schema $reviewSchema
            $reviewPath = Join-Path $run "stage-$stage-attempt-$attempt-review.json"
            $review | ConvertTo-Json | Set-Content -LiteralPath $reviewPath -Encoding UTF8
            foreach ($field in @('verdict', 'tests', 'findings', 'next_task')) {
                if ($review.$field -isnot [string]) { throw "Missing or invalid $field in $reviewPath" }
            }
            if ($review.verdict -cnotin @('PASS','REVISE','BLOCKED','ADVISE') -or
                [string]::IsNullOrWhiteSpace($review.tests) -or [string]::IsNullOrWhiteSpace($review.findings)) {
                throw "Incomplete review in $reviewPath"
            }
            $verdict = $review.verdict
            if (!$checksPassed -and $verdict -eq 'PASS') { $verdict = 'REVISE' }
            "", "## Opus - $verdict", $review.tests, $review.findings | Add-Content -LiteralPath $log -Encoding UTF8
            if ($verdict -eq 'BLOCKED') { throw $review.findings }
            if ($verdict -eq 'PASS') {
                if ($stage -lt 5) {
                    if ([string]::IsNullOrWhiteSpace($review.next_task)) { throw "Missing next handoff in $reviewPath" }
                    $handoff = Join-Path $run "STAGE_$($stage + 1)_HANDOFF.md"
                    $review.next_task | Set-Content -LiteralPath $handoff -Encoding UTF8
                }
                break
            }
            $feedback = "$($review.findings)`n$($review.tests)`n$checks"
            if ($attempt -eq 3 -or ($advice -and $verdict -eq 'ADVISE')) {
                throw "Stage $stage still needs attention after Astra's advice. See $log"
            }
            if (!$advice -and ($verdict -eq 'ADVISE' -or $attempt -eq 2)) {
                $reason = if ($verdict -eq 'ADVISE') { $review.findings } else { 'Two unsuccessful builder attempts.' }
                $advice = Get-AstraAdvice $reason "$exploration`n$feedback`n$report"
            }
        }
    }
    Write-Host "Local demo passed. Viva logs: $run"
} catch {
    if ($log) { "", "Stopped: $($_.Exception.Message)" | Add-Content -LiteralPath $log -Encoding UTF8 }
    throw
} finally {
    Pop-Location
    $lock.Dispose()
}
