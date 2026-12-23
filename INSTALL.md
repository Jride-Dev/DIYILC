# Install DIYILC on Windows 11 x64

[Open official downloads](https://jride-dev.github.io/DIYILC/#download) · [First project](docs/beta/QUICK_START.md) · [Troubleshooting](docs/beta/TROUBLESHOOTING.md)

**Pick one download.** Most people should choose the Windows installer. Check the version shown on the download page against the filename before opening it. The instructions below cover beta.8.

| Choose | What happens | Instructions |
|---|---|---|
| Windows installer (recommended) | Setup updates an existing installation, adds Start menu shortcuts and registers project files. Requires administrator approval. | [Install or upgrade](docs/beta/INSTALLATION.md) |
| Portable ZIP | Extract the complete folder yourself. No setup or file registration. | [Extract and launch](docs/beta/PORTABLE_INSTALLATION.md) |

Skip GitHub's **Source code** archives. Both Windows packages include the runtime. You do not need Python, Qt, FreeCAD, Blender, Git or any developer tools. These beta files are unsigned. [Check the file and read about Windows prompts](docs/beta/TROUBLESHOOTING.md).

Keep project files in a separate folder such as Documents\DIYILC Projects. [Updating an existing copy](docs/beta/UPDATING.md)

## 1. Find the right file

The [official download page](https://jride-dev.github.io/DIYILC/#download) has a button for each format. If you already installed DIYILC, choose the installer. Here is the beta.8 site build.

![Two download buttons, installer on the left and portable on the right](docs/installation/downloads.png)

On the [GitHub release](https://github.com/Jride-Dev/DIYILC/releases/tag/v0.9.0-beta.8), expand **Assets**. The installer name begins with **DIYILC-Setup**. The portable name begins with **DIYILC-Portable**. Ignore the two Source code entries.

![The public beta.8 release assets on GitHub](docs/installation/assets.png)

## 2. Use your chosen method

### Windows installer (recommended)

Open Downloads and double-click **DIYILC-Setup-0.9.0-beta.8-x64.exe**. Read the [Setup steps and security guidance](docs/beta/INSTALLATION.md). The program is unsigned. If blocked, ask your administrator for help. Leave Windows protections enabled.

Review the information page. Keep the suggested folder, choose **Create a desktop shortcut** if desired, then **Install** and **Finish**. Open DIYILC from Start. The installer was tested unattended, so the wizard pages are described in words. The welcome screen below belongs to the app.

### Portable ZIP (optional)

If you chose portable, right-click the ZIP in Downloads and choose **Extract All**. Windows may hide the .zip ending. Look for **Compressed (zipped) Folder**.

![Portable ZIP selected and Extract all in the Windows toolbar](docs/installation/zip.png)

Choose a new empty folder. Our screenshots show temporary Windows test paths. For your copy use `%LOCALAPPDATA%\Programs\DIYILC-Portable-0.9.0-beta.8`. [Full extraction instructions](docs/beta/PORTABLE_INSTALLATION.md).

![Windows Extract All dialog with the destination field selected](docs/installation/extract.png)

Open the inner **DIYILC** folder. Double-click the highlighted application. Keep **_internal** beside it. The full launch path is `%LOCALAPPDATA%\Programs\DIYILC-Portable-0.9.0-beta.8\DIYILC\DIYILC.exe`.

![The selected DIYILC executable beside its bundled dependencies](docs/installation/folder.png)

## 3. Check the first launch

Choose DIY Mode to start with guided questions or Expert Mode to see the detailed editing tools. If the welcome screen is skipped, the mode selector is at the top right. The next three pictures come from the packaged beta.8 application.

![The welcome screen with example projects](docs/installation/welcome.png)

Select **Help → About DIYILC**. Look for **application_version** and confirm **0.9.0-beta.8**. This picture shows the same beta.8 source build. The package format and date differ in installed and portable copies.

![About DIYILC with the beta.8 application version](docs/installation/about.png)

Choose **File → Open Strat example** and **File → Save As** to make a practice copy in Documents. For the illustrated audio practice board, select **Audio attenuator** on the welcome screen.

![DIY Mode with a practice assembly step](docs/installation/diy.png)

![Expert Mode with component catalog and two layout views](docs/installation/expert.png)

[Getting started](docs/beta/QUICK_START.md) · [Resolve build questions](docs/guided_build_review.md) · [Report a problem](docs/beta/TROUBLESHOOTING.md)
