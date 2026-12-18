# Essai du programme autonome : lance le .exe, envoie les touches (F1 à F12, N, ZQSD) et note images/s et captures.
# Prendre les verrous avant (verrou_ue et verrou, voir docs/UNREAL.md) ; l'exe doit être au premier plan (la fenêtre prend le focus toute seule).
#   powershell -File unreal/scripts/essai_exe.ps1 [-Scenario mesures|captures|marche] [-Dossier out/vieux_carre/jeu]
# mesures  : pour chaque lieu (F5 Bourbon, F6 Jackson, F7 nef) et chaque réglage (F1, F2, F3) : F9 (StartFPSChart), 15 s, F10 ; résultats dans <jeu>/.../Saved/Profiling/FPSChartStats
# captures : jour (Jackson), nuit (Bourbon, touche N), nef : F8 (HighResShot) ; copie dans out/vieux_carre/unreal/captures/exe_*.png
# diag     : captures d'essai sans/avec la touche N (diag_*.png)
# marche   : F12 (devant le portail), Maj+W 16 s : la caméra doit entrer dans la nef
param([string]$Scenario = "mesures", [string]$Dossier = "E:\Cities\CityGame\out\vieux_carre\jeu", [int]$Attente = 150)
Add-Type @"
using System; using System.Runtime.InteropServices;
public class Clavier {
  [DllImport("user32.dll")] public static extern void keybd_event(byte vk, byte scan, uint flags, UIntPtr extra);
  [DllImport("user32.dll")] public static extern bool SetForegroundWindow(IntPtr h);
  [DllImport("user32.dll")] public static extern bool ShowWindow(IntPtr h, int cmd);
  [DllImport("user32.dll")] public static extern uint MapVirtualKey(uint code, uint type);
}
"@
$VK = @{ F1 = 0x70; F2 = 0x71; F3 = 0x72; F4 = 0x73; F5 = 0x74; F6 = 0x75; F7 = 0x76; F8 = 0x77; F9 = 0x78; F10 = 0x79; F12 = 0x7B; N = 0x4E; W = 0x57; SHIFT = 0xA0 }
function Touche($nom, $duree = 0.25) {
  $k = [byte]$VK[$nom]; $sc = [byte][Clavier]::MapVirtualKey($k, 0)
  [Clavier]::keybd_event($k, $sc, 0, [UIntPtr]::Zero); Start-Sleep -Milliseconds ([int]($duree * 1000)); [Clavier]::keybd_event($k, $sc, 2, [UIntPtr]::Zero)
}
function Maintenir($noms, $secondes) {
  foreach ($n in $noms) { $k = [byte]$VK[$n]; [Clavier]::keybd_event($k, [byte][Clavier]::MapVirtualKey($k, 0), 0, [UIntPtr]::Zero) }
  Start-Sleep -Seconds $secondes
  foreach ($n in $noms) { $k = [byte]$VK[$n]; [Clavier]::keybd_event($k, [byte][Clavier]::MapVirtualKey($k, 0), 2, [UIntPtr]::Zero) }
}
$exe = Get-ChildItem -Path $Dossier -Recurse -Filter "VieuxCarre*.exe" | Where-Object { $_.FullName -match "Binaries" } | Select-Object -First 1
if (-not $exe) { throw "exe introuvable dans $Dossier" }
$racineJeu = $exe.Directory.Parent.Parent.FullName
Write-Host "exe : $($exe.FullName)"
$p = Start-Process -FilePath $exe.FullName -ArgumentList "-windowed", "-ResX=1600", "-ResY=900", "-nosplash", "-NoVerifyGC" -PassThru
try {
  Start-Sleep -Seconds $Attente
  $h = $p.MainWindowHandle
  [Clavier]::ShowWindow($h, 9) | Out-Null; [Clavier]::SetForegroundWindow($h) | Out-Null; Start-Sleep -Seconds 2
  $sortie = "E:\Cities\CityGame\out\vieux_carre\unreal\captures"
  $shots = Join-Path $racineJeu "Saved\Screenshots\Windows"
  function Capture($nom) {
    Touche "F8"; Start-Sleep -Seconds 10
    $f = Get-ChildItem -Path (Join-Path $racineJeu "Saved\Screenshots") -Recurse -Filter "*.png" -ErrorAction SilentlyContinue | Sort-Object LastWriteTime | Select-Object -Last 1
    if ($f) { Copy-Item $f.FullName (Join-Path $sortie $nom) -Force; Write-Host "capture $nom <- $($f.Name)" } else { Write-Host "capture $nom ABSENTE" }
  }
  if ($Scenario -eq "mesures") {
    foreach ($lieu in @("F5", "F6", "F7")) {
      Touche $lieu; Start-Sleep -Seconds 20
      foreach ($reg in @("F1", "F2", "F3")) {
        Touche $reg; Start-Sleep -Seconds 8
        Write-Host "$lieu $reg : mesure"; Touche "F9"; Start-Sleep -Seconds 15; Touche "F10"; Start-Sleep -Seconds 3
      }
    }
  } elseif ($Scenario -eq "captures") {
    Touche "F6"; Start-Sleep -Seconds 25; Capture "exe_jour.png"
    Touche "F5"; Start-Sleep -Seconds 20; Touche "N"; Start-Sleep -Seconds 15; Capture "exe_nuit.png"
    Touche "N"; Start-Sleep -Seconds 3
    Touche "F7"; Start-Sleep -Seconds 25; Capture "exe_nef.png"
  } elseif ($Scenario -eq "diag") {
    Touche "F7"; Start-Sleep -Seconds 25; Capture "diag_nef_sans_N.png"
    Touche "F5"; Start-Sleep -Seconds 20; Capture "diag_bourbon_jour.png"
    Touche "N"; Start-Sleep -Seconds 20; Capture "diag_bourbon_nuit.png"
    Touche "N"; Start-Sleep -Seconds 20; Capture "diag_bourbon_jour2.png"
  } elseif ($Scenario -eq "marche") {
    Touche "F12"; Start-Sleep -Seconds 20; Capture "exe_marche_0.png"
    Maintenir @("SHIFT", "W") 16; Start-Sleep -Seconds 3; Capture "exe_marche_1.png"
  }
} finally {
  if (-not $p.HasExited) { Stop-Process -Id $p.Id -Force }
}
Write-Host "journal : $racineJeu\Saved\Logs ; profils : $racineJeu\Saved\Profiling"
