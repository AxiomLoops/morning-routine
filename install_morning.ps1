# install_morning.ps1
# Zet de Morning One Thing runner op je Windows laptop.
# Draait alles behalve het zetten van je API key (dat doe je zelf, zie onderaan).
#
# Gebruik: rechtermuisknop op dit bestand > "Run with PowerShell",
# of in een PowerShell-venster:  .\install_morning.ps1

$ErrorActionPreference = "Stop"

$ScriptDir  = Split-Path -Parent $MyInvocation.MyCommand.Path
$ScriptPath = Join-Path $ScriptDir "morning_one_thing.py"
$Vault      = "C:\Users\dorus\life-os\MySecondBrain"
$InboxDir   = Join-Path $Vault "00-Inbox"
$Mornings   = Join-Path $InboxDir "Mornings"
$Braindump  = Join-Path $InboxDir "braindump.md"
$TaskName   = "MorningOneThing"
$RunAt      = "6:30am"

Write-Host "== Morning One Thing setup ==" -ForegroundColor Cyan

# 1. Python aanwezig?
$python = (Get-Command python -ErrorAction SilentlyContinue)
if (-not $python) {
    Write-Host "Python niet gevonden op PATH. Installeer Python (python.org of Microsoft Store) en draai dit script opnieuw." -ForegroundColor Red
    exit 1
}
$PythonExe = $python.Source
Write-Host "Python: $PythonExe"

# 2. De anthropic SDK installeren.
Write-Host "anthropic SDK installeren..."
& $PythonExe -m pip install --quiet --upgrade anthropic
if ($LASTEXITCODE -ne 0) { Write-Host "pip install faalde." -ForegroundColor Red; exit 1 }

# 3. Scaffold in de vault aanmaken.
New-Item -ItemType Directory -Force -Path $InboxDir | Out-Null
New-Item -ItemType Directory -Force -Path $Mornings | Out-Null
if (-not (Test-Path $Braindump)) {
    @"
# Braindump

Dump hier losse gedachten, een per regel of als blokjes. Wordt elke ochtend verwerkt, gearchiveerd en geleegd.

"@ | Set-Content -Path $Braindump -Encoding UTF8
    Write-Host "braindump.md aangemaakt in 00-Inbox."
}

# 4. Scheduled task registreren (vervangt bestaande met dezelfde naam).
if (Get-ScheduledTask -TaskName $TaskName -ErrorAction SilentlyContinue) {
    Unregister-ScheduledTask -TaskName $TaskName -Confirm:$false
}
$action   = New-ScheduledTaskAction -Execute $PythonExe -Argument "`"$ScriptPath`"" -WorkingDirectory $ScriptDir
$trigger  = New-ScheduledTaskTrigger -Daily -At $RunAt
# StartWhenAvailable vangt op dat de laptop om 6:30 sliep: hij draait dan zodra hij weer aan is.
$settings = New-ScheduledTaskSettingsSet -StartWhenAvailable -WakeToRun -DontStopOnIdleEnd
Register-ScheduledTask -TaskName $TaskName -Action $action -Trigger $trigger -Settings $settings `
    -Description "Schrijft elke ochtend de One Thing note in de Obsidian vault." | Out-Null
Write-Host "Scheduled task '$TaskName' geregistreerd, draait dagelijks om $RunAt." -ForegroundColor Green

Write-Host ""
Write-Host "Bijna klaar. Nog een ding dat ik niet voor je kan doen:" -ForegroundColor Yellow
Write-Host "  Zet je Anthropic API key als omgevingsvariabele met dit commando" -ForegroundColor Yellow
Write-Host "  (vervang de x-en door je eigen key):"
Write-Host '      setx ANTHROPIC_API_KEY "sk-ant-xxxxxxxx"' -ForegroundColor White
Write-Host ""
Write-Host "Daarna eenmalig testen (open een NIEUW PowerShell-venster zodat de key geladen is):"
Write-Host "      python `"$ScriptPath`"" -ForegroundColor White
Write-Host ""
Write-Host "De note verschijnt in 00-Inbox\Mornings\. Dumpen doe je in 00-Inbox\braindump.md."
