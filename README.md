# Opatrip Tour Image Downloader

A small desktop app for Windows and Mac. Paste an Opatrip tour link, choose a
folder, and click **Download images**. The app creates a folder named after
the tour and saves all of its images in order (`01.jpg`, `02.jpg`, ...).

## Download

Go to the **Releases** section of this page and download the file for your computer:

| Computer | File |
|---|---|
| Windows | `OpatripDownloader-Windows.exe` |
| Mac with an Apple chip (M1, M2, M3, M4...) | `OpatripDownloader-Mac-AppleSilicon.zip` |
| Mac with an Intel chip | `OpatripDownloader-Mac-Intel.zip` |

Not sure which Mac you have? Apple menu → **About This Mac** → look at "Chip" or "Processor".

## First time opening

The app is not signed with a paid developer certificate, so each system warns once:

- **Windows:** if a blue "Windows protected your PC" box appears, click **More info → Run anyway**.
- **Mac:** unzip the file, then right-click **OpatripDownloader** → **Open** → **Open**.
  If macOS still refuses: **System Settings → Privacy & Security**, scroll down and click **Open Anyway**.

After the first time, it opens normally.

## How to use

1. Copy the tour's link from opatrip.com and paste it into **Tour link**.
2. Click **Browse...** and choose where to save.
3. Click **Download images**. When it finishes, it offers to open the folder.

## For the maintainer: publishing a new version

The apps are built automatically by GitHub (see `.github/workflows/build.yml`).

1. Change `opatrip_downloader.py` and push it to `main`. GitHub builds all three versions;
   you can test them from the **Actions** tab → latest run → **Artifacts**.
2. To publish them for users, create a release: **Releases → Draft a new release**,
   type a new tag such as `v1.0.1` in "Choose a tag" → **Create new tag**, then **Publish release**.
   GitHub builds the apps and attaches them to that release within a few minutes.

Run from source instead (any system with Python 3.10+): `python opatrip_downloader.py`
