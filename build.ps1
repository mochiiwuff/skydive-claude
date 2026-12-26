# Compile mains.exe avec le compilateur C# livre avec Windows. -Sortie : autre nom de fichier, pour essayer sans couper l'app.
param([string]$Sortie = 'mains.exe')
$fx = Join-Path $env:WINDIR 'Microsoft.NET\Framework64\v4.0.30319'
$wm = Join-Path $env:WINDIR 'System32\WinMetadata'
$refs = 'UIAutomationClient.dll', 'UIAutomationTypes.dll', 'WindowsBase.dll', 'System.Core.dll', 'System.Drawing.dll', "$fx\System.Runtime.dll", "$fx\System.Runtime.WindowsRuntime.dll" +
    ('Foundation', 'Media', 'Graphics', 'Globalization', 'Storage', 'Security' | ForEach-Object { "$wm\Windows.$_.winmd" })
& (Join-Path $fx 'csc.exe') /nologo /optimize+ /platform:x64 /codepage:65001 "/out:$PSScriptRoot\$Sortie" "/lib:$fx\WPF" ($refs | ForEach-Object { "/r:$_" }) "$PSScriptRoot\mains.cs"
exit $LASTEXITCODE
