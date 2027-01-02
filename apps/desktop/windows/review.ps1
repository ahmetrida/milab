# Exercise only the UI Automation subtree of the disposable test process started by window.py.
param(
    [Parameter(Mandatory)][long] $Handle,
    [Parameter(Mandatory)][int] $ProcessId,
    [Parameter(Mandatory)][ValidateSet("accept", "decline")][string] $Choice
)
$ErrorActionPreference = 'Stop'
if ($env:GITHUB_ACTIONS -ne 'true' -or $env:MERIDIAN_RUNNER_ENVIRONMENT -ne 'github-hosted') {
    throw 'The Windows package review test requires a hosted Actions runner.'
}
Add-Type -AssemblyName UIAutomationClient
Add-Type -AssemblyName UIAutomationTypes
$root = [System.Windows.Automation.AutomationElement]::FromHandle([IntPtr] $Handle)
if ($root.Current.ProcessId -ne $ProcessId -or $root.Current.Name -notlike '*Meridian Inference Lab*Windows test build*') {
    throw 'Unexpected Windows test window.'
}

function Find-ReviewControl([string] $Name, [System.Windows.Automation.ControlType] $Type) {
    $filter = [System.Windows.Automation.AndCondition]::new(
        [System.Windows.Automation.PropertyCondition]::new(
            [System.Windows.Automation.AutomationElement]::NameProperty, $Name),
        [System.Windows.Automation.PropertyCondition]::new(
            [System.Windows.Automation.AutomationElement]::ControlTypeProperty, $Type))
    return $root.FindFirst([System.Windows.Automation.TreeScope]::Descendants, $filter)
}

$timer = [System.Diagnostics.Stopwatch]::StartNew()
do {
    $box = Find-ReviewControl 'I agree to the Windows component conditions' ([System.Windows.Automation.ControlType]::CheckBox)
    $yes = Find-ReviewControl 'Accept and continue' ([System.Windows.Automation.ControlType]::Button)
    $no = Find-ReviewControl 'Decline and close' ([System.Windows.Automation.ControlType]::Button)
    if ($box -and $yes -and $no) { break }
    Start-Sleep -Milliseconds 250
} while ($timer.Elapsed.TotalSeconds -lt 35)
if (-not $box -or -not $yes -or -not $no) { throw 'Windows component review did not appear.' }
$toggle = $box.GetCurrentPattern([System.Windows.Automation.TogglePattern]::Pattern)
if ($toggle.Current.ToggleState -ne [System.Windows.Automation.ToggleState]::Off -or $yes.Current.IsEnabled) {
    throw 'Expected an empty checkbox and disabled acceptance.'
}
if ($Choice -eq 'decline') {
    $no.GetCurrentPattern([System.Windows.Automation.InvokePattern]::Pattern).Invoke()
} else {
    $toggle.Toggle()
    $timer.Restart()
    while (-not $yes.Current.IsEnabled -and $timer.Elapsed.TotalSeconds -lt 5) {
        Start-Sleep -Milliseconds 100
    }
    if ($toggle.Current.ToggleState -ne [System.Windows.Automation.ToggleState]::On -or -not $yes.Current.IsEnabled) {
        throw 'Expected an explicit checked choice before continuing.'
    }
    $yes.GetCurrentPattern([System.Windows.Automation.InvokePattern]::Pattern).Invoke()
}
