import hashlib, json, plistlib, re, sys, zipfile
from pathlib import Path
from urllib.request import urlopen

repo = "riccardorizz/YTMusicUltimate"
raw = f"https://raw.githubusercontent.com/{repo}/main/"
with urlopen(f"https://api.github.com/repos/{repo}/releases/latest", timeout=30) as response:
    release = json.load(response)
asset, = [a for a in release["assets"] if a["name"] == "YTMusicUltimate.ipa"]
url = asset["browser_download_url"]
if not url.startswith(f"https://github.com/{repo}/releases/download/"):
    raise ValueError(url)
if len(sys.argv) > 1:
    data = Path(sys.argv[1]).read_bytes()
else:
    with urlopen(url, timeout=180) as response:
        data = response.read()
digest = "sha256:" + hashlib.sha256(data).hexdigest()
if len(data) != asset["size"] or asset.get("digest") not in (None, digest):
    raise ValueError("Invalid asset size or digest")

import io
permissions, privacy = set(), {}
with zipfile.ZipFile(io.BytesIO(data)) as ipa:
    root, = [n for n in ipa.namelist() if re.fullmatch(r"Payload/[^/]+\.app/Info.plist", n)]
    info = plistlib.loads(ipa.read(root))
    for name in ipa.namelist():
        if name != root and not name.endswith(".appex/Info.plist"):
            continue
        p = plistlib.loads(ipa.read(name))
        privacy.update({k:v for k,v in p.items() if "UsageDescription" in k})
        binary = ipa.read(name[:-10] + p["CFBundleExecutable"])
        for match in re.finditer(bytes.fromhex("fade7171"), binary):
            i = match.start()
            size = int.from_bytes(binary[i+4:i+8], "big")
            if binary[i+8:i+13] in (b"<?xml", b"<plis"):
                permissions.update(plistlib.loads(binary[i+8:i+size]))
if not permissions or info["CFBundleIdentifier"] != "com.google.ios.youtubemusic":
    raise ValueError("Check signing metadata and bundle ID")
version = info["CFBundleShortVersionString"]
date = release["published_at"][:10]
notes = release["body"] or f"YTMusicUltimate {version}"
v = dict(version=version, date=date, localizedDescription=notes, downloadURL=url,
         size=len(data), minOSVersion=info["MinimumOSVersion"])
icon = raw + "Resources/icon.png"
app = dict(name="YTMusicUltimate", bundleIdentifier=info["CFBundleIdentifier"],
           developerName="riccardorizz", localizedDescription="YouTube Music con YTMusicUltimate.",
           iconURL=icon, version=version, versionDate=date, versionDescription=notes,
           downloadURL=url, size=len(data), versions=[v],
           appPermissions=dict(entitlements=sorted(permissions), privacy=privacy))
feed = dict(name="Riccardo Apps", identifier="io.github.riccardorizz.apps",
            sourceURL=raw+"source.json", iconURL=icon, apps=[app], news=[])

def save(filename, source):
    Path(filename).write_bytes((json.dumps(source, indent=2, ensure_ascii=False)+"\n").encode())

# Keep the original subscription URL for existing Riccardo Apps users.
with urlopen("https://raw.githubusercontent.com/riccardorizz/EeveeSpotify/main/source.json", timeout=30) as response:
    spotify, = json.load(response)["apps"]
if spotify["bundleIdentifier"] != "com.spotify.client" or not spotify["downloadURL"].startswith(
        "https://github.com/riccardorizz/EeveeSpotify/releases/download/"):
    raise ValueError("Unexpected Spotify source")
save("youtube.json", dict(feed, name="YTMusicUltimate",
     identifier="io.github.riccardorizz.ytmusicultimate", sourceURL=raw+"youtube.json"))
save("source.json", dict(feed, apps=[app, spotify]))
print(version, digest, len(permissions), len(privacy))
