"""Opatrip Tour Image Downloader.

Paste an Opatrip tour link, choose a folder, and the tool creates a
sub-folder named after the tour and downloads all of its images in order.
"""

import io
import json
import os
import queue
import re
import subprocess
import sys
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
import tkinter as tk
from tkinter import filedialog, messagebox, ttk

from PIL import Image

USER_AGENT = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) TourImageDownloader/1.0"
TIMEOUT = 120          # seconds to wait for a response on a slow connection
IMAGE_RETRIES = 4      # extra attempts per image if the download drops partway
RETRY_WAIT = 2         # seconds to wait before each retry (doubles each time)


# --------------------------------------------------------------------------- core

def api_url_from_tour_link(link: str) -> str:
    """Turn https://opatrip.com/destinations/... into https://opatrip.com/api/destinations/..."""
    link = link.strip()
    if not re.match(r"^https?://", link, re.I):
        link = "https://" + link
    parts = urllib.parse.urlsplit(link)
    host = parts.netloc.lower()
    if not (host == "opatrip.com" or host.endswith(".opatrip.com")):
        raise ValueError("Please paste a link from opatrip.com.")
    path = parts.path.strip("/")
    if not path:
        raise ValueError("That link does not point to a tour page.")
    if path.startswith("api/"):
        path = path[4:]
    return f"{parts.scheme}://{parts.netloc}/api/{path}"


def http_get(url: str) -> bytes:
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(req, timeout=TIMEOUT) as resp:
        expected = resp.headers.get("Content-Length")
        content = resp.read()
        # A slow or dropped connection can hand back a short read without
        # raising an error; catch that case too, not just IncompleteRead.
        if expected is not None and len(content) != int(expected):
            raise OSError(f"got {len(content)} of {expected} expected bytes")
        return content


def http_get_with_retries(url: str, on_retry=None) -> bytes:
    """Like http_get, but tries again if a slow/unstable connection cuts the
    download short (IncompleteRead, a timeout, a short read, ...)."""
    last_exc = None
    for attempt in range(1 + IMAGE_RETRIES):
        try:
            return http_get(url)
        except Exception as exc:  # noqa: BLE001 - genuinely want to retry on anything
            last_exc = exc
            if attempt < IMAGE_RETRIES:
                if on_retry:
                    on_retry(attempt + 1, IMAGE_RETRIES, exc)
                time.sleep(RETRY_WAIT * (2 ** attempt))
    raise last_exc


def fetch_tour(link: str):
    """Return (title, [image urls in display order])."""
    data = json.loads(http_get_with_retries(api_url_from_tour_link(link)).decode("utf-8"))
    tour = data.get("data") if isinstance(data, dict) else None
    if not isinstance(tour, dict):
        raise ValueError("No tour was found at that link.")
    title = (tour.get("title") or tour.get("slug") or "Opatrip tour").strip()
    images = tour.get("images") or []
    images = sorted(
        (img for img in images if isinstance(img, dict) and img.get("url")),
        key=lambda img: img.get("position") if isinstance(img.get("position"), int) else 10**6,
    )
    urls, seen = [], set()
    for img in images:
        if img["url"] not in seen:
            seen.add(img["url"])
            urls.append(img["url"])
    if not urls:
        raise ValueError("This tour has no images.")
    return title, urls


def safe_folder_name(name: str) -> str:
    name = re.sub(r'[<>:"/\\|?*\x00-\x1f]', "", name)
    name = re.sub(r"\s+", " ", name).strip(" .")
    return name[:150] or "Opatrip tour"


def unique_folder(parent: str, name: str) -> str:
    path = os.path.join(parent, name)
    n = 2
    while os.path.exists(path):
        path = os.path.join(parent, f"{name} ({n})")
        n += 1
    return path


def as_png(content: bytes) -> bytes:
    """Decode whatever format the image came in (webp, jpg, ...) and
    re-encode it as PNG, so every saved file is a real .png regardless of
    what the source served."""
    with Image.open(io.BytesIO(content)) as img:
        if img.mode not in ("RGB", "RGBA", "L", "LA"):
            img = img.convert("RGBA" if "A" in img.getbands() else "RGB")
        out = io.BytesIO()
        img.save(out, format="PNG")
        return out.getvalue()


def download_tour(link: str, parent: str, report):
    """report(kind, *args): 'status', text | 'total', n | 'progress', i | 'done', folder, ok, failed"""
    report("status", "Reading tour details...")
    title, urls = fetch_tour(link)
    folder = unique_folder(parent, safe_folder_name(title))
    os.makedirs(folder)
    report("total", len(urls))
    width = max(2, len(str(len(urls))))
    failed = []
    for i, url in enumerate(urls, start=1):
        def on_retry(attempt, total, exc, i=i):
            report("status", f"Image {i} of {len(urls)} dropped, retrying ({attempt}/{total})...")

        report("status", f"Downloading image {i} of {len(urls)}...")
        try:
            content = http_get_with_retries(url, on_retry=on_retry)
            png = as_png(content)
            with open(os.path.join(folder, f"{i:0{width}d}.png"), "wb") as f:
                f.write(png)
        except Exception as exc:  # keep going with the rest
            failed.append(f"{i}: {url} ({exc})")
        report("progress", i)
    report("done", folder, len(urls) - len(failed), failed)


# ---------------------------------------------------------------------------- GUI

def open_folder(folder: str):
    """Open a folder in Explorer (Windows), Finder (macOS) or the Linux file manager."""
    if sys.platform.startswith("win"):
        os.startfile(folder)
    elif sys.platform == "darwin":
        subprocess.Popen(["open", folder])
    else:
        subprocess.Popen(["xdg-open", folder])


class App(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("Opatrip Tour Image Downloader")
        self.resizable(False, False)
        self.events = queue.Queue()

        pad = {"padx": 10, "pady": 6}
        frm = ttk.Frame(self, padding=12)
        frm.grid()

        ttk.Label(frm, text="Tour link:").grid(row=0, column=0, sticky="w", **pad)
        self.link = tk.StringVar()
        link_entry = ttk.Entry(frm, textvariable=self.link, width=70)
        link_entry.grid(row=0, column=1, columnspan=2, sticky="we", **pad)
        link_entry.focus()

        ttk.Label(frm, text="Save to:").grid(row=1, column=0, sticky="w", **pad)
        self.folder = tk.StringVar(value=os.path.join(os.path.expanduser("~"), "Downloads"))
        ttk.Entry(frm, textvariable=self.folder, width=58).grid(row=1, column=1, sticky="we", **pad)
        ttk.Button(frm, text="Browse...", command=self.browse).grid(row=1, column=2, sticky="e", **pad)

        self.button = ttk.Button(frm, text="Download images", command=self.start)
        self.button.grid(row=2, column=0, columnspan=3, **pad)

        self.bar = ttk.Progressbar(frm, length=520, mode="determinate")
        self.bar.grid(row=3, column=0, columnspan=3, **pad)
        self.status = tk.StringVar(value="Paste a tour link, choose a folder, then click Download.")
        ttk.Label(frm, textvariable=self.status).grid(row=4, column=0, columnspan=3, sticky="w", **pad)

        self.bind("<Return>", lambda _e: self.start())

    def browse(self):
        chosen = filedialog.askdirectory(initialdir=self.folder.get() or None, title="Choose where to save")
        if chosen:
            self.folder.set(os.path.normpath(chosen))

    def start(self):
        if str(self.button["state"]) == "disabled":
            return
        link, parent = self.link.get().strip(), self.folder.get().strip()
        if not link:
            messagebox.showwarning("Missing link", "Please paste a tour link.")
            return
        if not parent or not os.path.isdir(parent):
            messagebox.showwarning("Missing folder", "Please choose a folder that exists.")
            return
        self.button.state(["disabled"])
        self.bar["value"] = 0
        threading.Thread(target=self.worker, args=(link, parent), daemon=True).start()
        self.after(100, self.poll)

    def worker(self, link, parent):
        try:
            download_tour(link, parent, lambda *a: self.events.put(a))
        except Exception as exc:
            self.events.put(("error", str(exc) or exc.__class__.__name__))

    def poll(self):
        finished = False
        while not self.events.empty():
            kind, *args = self.events.get()
            if kind == "status":
                self.status.set(args[0])
            elif kind == "total":
                self.bar["maximum"] = args[0]
            elif kind == "progress":
                self.bar["value"] = args[0]
            elif kind == "done":
                folder, ok, failed = args
                finished = True
                self.status.set(f"Saved {ok} image(s) to {folder}")
                msg = f"Saved {ok} image(s) to:\n{folder}"
                if failed:
                    msg += f"\n\n{len(failed)} image(s) failed:\n" + "\n".join(failed[:10])
                    messagebox.showwarning("Finished with errors", msg)
                else:
                    if messagebox.askyesno("Done", msg + "\n\nOpen the folder?"):
                        open_folder(folder)
            elif kind == "error":
                finished = True
                self.status.set("Failed: " + args[0])
                messagebox.showerror("Could not download", args[0])
        if finished:
            self.button.state(["!disabled"])
        else:
            self.after(100, self.poll)


if __name__ == "__main__":
    App().mainloop()
