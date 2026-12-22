# Portable ZIP on Windows 11 x64

Choose this instead of Setup if you prefer to keep the program in your own folder. Only one download is needed.

1. On the [official download page](https://jride-dev.github.io/DIYILC/#download), click **Download Portable ZIP**.
2. In File Explorer open Downloads. Find `DIYILC-Portable-0.9.0-beta.8-x64.zip`. Avoid GitHub's **Source code (zip)**. This beta is unsigned. [Check your download](TROUBLESHOOTING.md).
3. Right-click the ZIP and choose **Extract All**. Do not open the program inside the ZIP.
4. Replace the suggested destination with a new empty folder. Paste `%LOCALAPPDATA%\Programs\DIYILC-Portable-0.9.0-beta.8` into File Explorer's address bar to locate it after extraction. If the wizard requires a full path, open `%LOCALAPPDATA%` first, copy the expanded path and add `\Programs\DIYILC-Portable-0.9.0-beta.8`.
5. Click **Extract** and wait until it finishes. Extract everything, never just the EXE.
6. Open the destination and then the **DIYILC** folder. Keep **_internal** and everything in it beside **DIYILC.exe**. It contains essential libraries, models and other resources.
7. Double-click `%LOCALAPPDATA%\Programs\DIYILC-Portable-0.9.0-beta.8\DIYILC\DIYILC.exe`. With extensions hidden, look for **DIYILC** with type **Application**.
8. For a shortcut, right-click that application, choose **Show more options > Send to > Desktop (create shortcut)**.
9. In **Help > About DIYILC**, check that application_version reads **0.9.0-beta.8**.
10. Select **File > Open Strat example**. Choose **File > Save As** and save to Documents outside the application folder.

The portable app can share preferences in `%APPDATA%\DIYILC` and logs in `%LOCALAPPDATA%\DIYILC\logs` with the installed edition. Double-clicking a project can still open the installed edition. Use File > Open from your preferred copy. [Update a portable copy](UPDATING.md).
