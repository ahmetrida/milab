# Meridian Inference Lab · Windows Test ZIP

I, Ahmet Rida, provide this unsigned build so you can test Meridian in a separate profile. You can open saved test results without running another benchmark. For a new run, save other work first. Inference can use substantial CPU, GPU and memory. You do not need administrator access or a development toolchain.

Use Windows 11 x64 with WebView2 Runtime and the Microsoft Visual C++ v14 x64 runtime already present. The test ZIP uses its own profile. Do not install prerequisites or switch profiles just to perform a test. The [Windows Installer Guide](https://github.com/ahmetrida/milab/blob/main/docs/WINDOWS-INSTALLER.md) covers the ordinary app separately.

Before opening the app, compare the SHA-256 of `Meridian-Windows-review.zip` with the successful Windows job. Read the eight documents and the notices in `test-zip`. **Stop on any security warning, unexpected administrator prompt or mismatch. Keep Windows protections enabled.**

If you only want to inspect the new Windows review or reopen saved test history, skip to step 2. No model or connection is needed.

## 1. Check your existing model

Open **Start**, type **PowerShell** and open it normally. Run these lines one at a time.

```powershell
ollama --version
ollama list
```

Use **smollm2:135m** if listed. Otherwise **qwen3:4b** works for this check and may take longer. If neither is available, pause here. Do not pull a model for this test. Keep private tags, model IDs and folder paths to yourself.

## 2. Verify the ZIP before opening it

1. Obtain **Meridian-Windows-x64-test.zip** from the matching successful **Desktop checks** run in [ahmetrida/milab](https://github.com/ahmetrida/milab/actions/workflows/desktop.yml). Sign in to GitHub if required. Match the branch and source revision to the build record. Use the SHA-256 value printed at the end of **Extract the portable ZIP and exercise a real Windows restart**. A copy I supply directly should have the same hash.
2. In File Explorer, open the folder containing the ZIP. Click the address bar, type `powershell` and press **Enter**. This opens a normal PowerShell window in that folder.
3. Paste this command and press **Enter**. It reads the ZIP and prints its file fingerprint.

```powershell
(Get-FileHash -LiteralPath '.\Meridian-Windows-x64-test.zip' -Algorithm SHA256).Hash
```

4. Compare all 64 characters with the expected hash. Capitalization does not matter. If you see a different hash or cannot verify the source, stop. A matching hash checks the downloaded bytes. It does not establish publisher identity or guarantee safety.
5. Right-click the ZIP, choose **Extract All** and use a new, empty local folder. Keep the whole folder together, including **resources**. Open **Meridian.exe** in the extracted folder. If Windows warns or blocks it, stop and report the warning text. Keep SmartScreen, antivirus and other protections enabled. If WebView2 is missing, report the message before installing anything.

### Review the Windows components

Before opening test history for the first time, read **Windows component conditions**. Use Tab to focus the text and the arrow or Page Down keys to scroll through it. The checkbox starts clear.

- **Decline and close** leaves your history closed. You can also close the window.
- If you agree, check **I agree to the Windows component conditions** and select **Accept and continue**. The app records the accepted revision under `%LOCALAPPDATA%\MeridianValidation`. The file contains only a checksum. The app asks again when the terms change.
- This decision opens the test profile. It does not connect to Ollama. On first connection, revision 3 requires a separate decision on both documents, even if you accepted an older revision.

If the choice cannot be saved or read, leave the profile intact. Check free space and account access. Do not edit the acceptance file or delete the history folder.

### Optional offline check after an upgrade

If you already saved a comparison of the two limits, close the previous test window, verify the new download as above and open the new **Windows test build**. Stay disconnected.

1. Choose **Comparison** and open your saved comparison. Check the original reference and output limits.
2. If an earlier-method warning appears, choose **Compare with current method**. The app uses your saved trials. You can save the updated comparison under a separate name.
3. Under **Measurement**, select **Generation speed**. For a run that generated only one token per request, expect a dash in place of each speed. Check that **Elapsed time** still shows the recorded times. Different limits still prevent paired differences.

This completes the upgrade check. You can close Meridian without running any models. The following steps are for a fresh test.

## 3. Connect only when ready

1. Look for **Windows test build** and **Overview**. Stop if the label is missing or if you see history from the ordinary application. A newer validation build can read earlier test records. Close the older test window first. To check a saved comparison, stay disconnected and open **Comparison**. You can check previous results without running either test again.
2. Choose **Connect Ollama**. On first use both agreements should be unchecked. Read the General Terms and Conditions and Usage Conditions. Continue only if comfortable with both. Check both boxes and choose **Connect Ollama**.
3. If connection fails, open Ollama normally from Start, repeat `ollama list` and try **Retry connection** once. If your local model is unavailable or marked as remote, stop here. Skip model downloads and use only the built-in prompts.

To check the model list without running a benchmark, open **Model Library → Installed**. Look for your existing tag and the time beside **Models checked**. Switch to another window and back, or choose **Refresh**. The same model should remain available if the list has not changed.

## 4. Run Exact Check twice

1. Select **Open Benchmark Lab**. Choose the installed tag under **Model**, then **Exact Check**. Expand **Advanced settings**. Use **3** measured repeats, **128** for the output limit and **4,096** for context. Leave thinking at the model default and **Include a cold start** unchecked.
2. Select **Review benchmark**. Expect three prompts, nine measured requests and twelve total requests including the warm-ups. Confirm the model and choose **Start benchmark**. If the PC becomes unresponsive or a request stalls, use **Stop benchmark** and **Stop operation** when the app responds. Avoid ending processes.
3. When the benchmark ends, choose **Open results**. Note **Completed requests**, **Reached output limit** and **Eligible answers**. A low exact score can be valid. The format of the answer matters.
4. Expand **Prepare another run** and choose **Use settings in Lab**. Change only **Output limit** to **1**. Review and start this separate run. A short-limit warning is expected. Look at the same counts again. An answer stopped at the limit must be excluded from scoring. A thinking model may produce no visible answer. If no answers qualify, the score should be inconclusive.
5. In **Comparison**, select the 128-token run first, then the one-token run. Check each output limit in its slot. Use **Compare selected**. The first should be the reference. Look for **Differences withheld**, the two limits side by side and the reason. Expand **Exclusions** to inspect individual prompt counts. Save the comparison under a name you will recognise.

## 5. Stop and reopen safely

1. In **Benchmark Lab**, choose **Complete benchmark**. Set **Output limit** to **128** and **Measured repeats** to **1**. Keep cold start off. Review and start it. This is a cancellation check. You do not need to finish all 120 prompts.
2. After at least two trials are saved, choose **Stop benchmark**, then **Stop operation**. Wait for **Benchmark cancelled**. Open the results and note the final number beside **Trial evidence**. A request already in progress may finish during cancellation.
3. Close Meridian normally. Reopen the same **Meridian.exe** and stay disconnected. Select **Review saved trials** or go to **Benchmark Results**. Check the saved count, the cancelled status and the two earlier runs. Nothing should restart on its own. In **Comparison**, open the saved comparison and check both limits and the reference order.
4. In PowerShell run `ollama list` again. Your models should still be present. No forced crash, reboot, uninstall or database edit is needed.

## If storage runs low

Keep your history folder intact. If a start is refused, restore free space or folder access and choose **Review benchmark** again. If you see **Benchmark stopped · status not saved**, restore storage and select **Check progress**. This checks the interruption record without repeating the benchmark. If you already closed the window, reopen the same test app and allow up to 45 seconds for recovery after the last update. There is no need to fill a drive or change permissions to test this.

## What to report privately

For help, email me at [support@ahmetrida.com](mailto:support@ahmetrida.com). Include only the steps you tried. For benchmark issues, include the Windows and Ollama versions, public model tag, three counts for each Exact Check, comparison outcome and whether the cancelled count survived reopening. If blocked, send the step number and the warning text with personal information removed. Avoid sharing your full desktop, database, reports, serial numbers or private model names. Use [GitHub Security](https://github.com/ahmetrida/milab/security/advisories/new) for vulnerabilities.

Test data stays under `%LOCALAPPDATA%\MeridianValidation\LocalInferenceLab`. The test window keeps its WebView2 data and preferences under `%LOCALAPPDATA%\com.ahmetrida.meridian.validation`. Reopening the same test build reuses these folders. The ordinary history folder is separate. Closing Meridian leaves the Ollama service and any model files under your control.
