# Meridian Inference Lab · Windows Installer

I, Ahmet Rida, provide this unsigned Windows 11 x64 installer for testing. Choose it to use Meridian with your ordinary profile. For a separate history, use the ZIP labelled **Windows test build**. The browser launcher is a different program.

**Stop on a security warning, an unexpected administrator prompt or a checksum mismatch.** Keep SmartScreen, antivirus and other protections enabled. A verified Git commit does not sign the executable.

## Before You Install

1. Find the exact source revision in the project's [Desktop Checks](https://github.com/ahmetrida/milab/actions/workflows/desktop.yml). Confirm the Windows job succeeded. Download the matching `Meridian-Windows-review.zip` first. Compare its SHA-256 with the value in the Windows job log.
2. Extract the review archive to a new folder. Read the eight files in `documents` and the package notices, runtime conditions and source information in `setup`. Review the usage conditions before using a third-party model. No application needs to run for this review.
3. Download `Meridian-0.1.0-windows-x64-setup.exe` from the same run. Open normal PowerShell in the download folder. Run the corresponding line below for each file. Compare all 64 characters of the installer hash with `ARTIFACTS.sha256` and the job log.
4. Close Meridian and back up any existing profile before installing. Skip this test if the PC is managed and you lack approval, if an earlier installation is present, or if you cannot protect your data.

```powershell
(Get-FileHash -LiteralPath '.\Meridian-Windows-review.zip' -Algorithm SHA256).Hash
(Get-FileHash -LiteralPath '.\Meridian-0.1.0-windows-x64-setup.exe' -Algorithm SHA256).Hash
```

Setup checks for [Microsoft Edge WebView2 Runtime](https://developer.microsoft.com/en-us/microsoft-edge/webview2/) and the [Microsoft Visual C++ v14 x64 runtime](https://learn.microsoft.com/en-us/cpp/windows/latest-supported-vc-redist). Windows provides its own Universal CRT. If a prerequisite is missing, stop and review the Microsoft instructions separately. Setup does not install prerequisites, run Ollama, download a model or start a benchmark.

## Install And Check

1. Double-click the verified installer. Review the location and conditions. Continue only if you accept them. Expect a per-user install in `%LOCALAPPDATA%\Programs\Meridian Inference Lab` and one Start menu entry. Setup refuses to replace an existing folder.
2. Start **Meridian Inference Lab** from Start. Look for Overview. The ordinary app should have no **Windows test build** banner. Stay disconnected for the first check.
3. Open **Settings → About Meridian** using the keyboard. Check all eight documents are available offline. Open **General Terms and Conditions**, read the Windows conditions and press Escape. Check focus returns to its button.
4. On a new profile or one with an earlier agreement, choose **Connect Ollama** to review revision 3. Both boxes should be clear. Choose **Not now**. You can review saved results without connecting.
5. Close and reopen normally. Check that the profile has the expected history and that no operation resumes automatically.

## Data And Removal

The installed app uses `%LOCALAPPDATA%\LocalInferenceLab` for history and `%LOCALAPPDATA%\com.ahmetrida.meridian` for webview data. The test ZIP uses `%LOCALAPPDATA%\MeridianValidation\LocalInferenceLab` and `%LOCALAPPDATA%\com.ahmetrida.meridian.validation`. Keep backups private and close the application before copying the folders.

To remove an installation, close Meridian and go to **Settings → Apps → Installed apps → Meridian Inference Lab → Uninstall**. This removes the program, its registration and its shortcut. It preserves history, preferences, reports, Ollama and model files. An unrelated file can keep the installation folder from disappearing. Check its contents before attempting a new installation. Never delete a profile folder to fix setup.

To change versions, verify the new package, back up the closed profile, uninstall the old program and then install the new one. Keep the previous installer and its corresponding backup until you have confirmed your records. Avoid opening a newer database in an older application.

For setup help, email me at [support@ahmetrida.com](mailto:support@ahmetrida.com). Include the Windows version, step and redacted error. Keep local paths, user names, logs and history private. For a vulnerability, [contact me privately on GitHub](https://github.com/ahmetrida/milab/security/advisories/new).
