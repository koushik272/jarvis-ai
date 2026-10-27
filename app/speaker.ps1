param(
    [Parameter(Mandatory=$true)]
    [string]$Text,
    [int]$Rate = 0,
    [int]$Volume = 100,
    [string]$Voice = ""
)

try {
    Add-Type -AssemblyName System.Speech
    $synth = New-Object System.Speech.Synthesis.SpeechSynthesizer
    if ($Rate -ne 0) {
        $synth.Rate = [Math]::Max(-10, [Math]::Min(10, $Rate))
    }
    if ($Volume -gt 0) {
        $synth.Volume = [Math]::Max(0, [Math]::Min(100, $Volume))
    }
    if ($Voice -ne "") {
        try {
            $synth.SelectVoice($Voice)
        } catch {}
    }
    $synth.Speak($Text)
} catch {
    Write-Error $_
    exit 1
}
