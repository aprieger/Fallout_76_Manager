FALLOUT 76 RESEARCH EXTRACTION

This creates one ZIP containing selected raw game record types and extracted
curve tables. It does not change your game or upload anything. The package
contains game data, so review it before sharing or making it public.

REQUIREMENTS

Windows 10/11, Python 3.10 or newer, and your own Fallout 76 files.
Install Python from https://www.python.org/downloads/ if needed. Make sure
the Python launcher (py) is selected during installation.

RUNNING IT

1. Unzip this tool into a folder you can write to, such as Downloads.
2. Double-click Start-Extraction.bat.
3. Drag SeventySix.esm into the window and press Enter.
4. Drag SeventySix - Startup.ba2 into the window and press Enter.
   Alternatively, drag the folder where B.A.E. extracted the archive. The
   folder should contain misc/curvetables/json or be that json folder itself.
5. Enter your game version if known, otherwise press Enter.
6. Wait until it says it created a ZIP. The ZIP will be alongside the script.
7. Upload the generated ZIP in this conversation if it is small enough.

Game files are typically in your Fallout 76 Data folder. Exact locations
vary depending on Steam, Microsoft Store and custom installations. You can
use the game launcher's option to browse local files.

The ZIP includes records.jsonl with raw fields from all records of selected
types, including weapons, armor, mods, projectiles, effects, recipes, curves
and keywords. It also includes curve JSON files and a manifest with record
counts, per-record hashes, curve hashes, ESM SHA-256, and the BA2 SHA-256
when the BA2 was used directly. The version is only recorded if you supply it.
It does not include your inventory, account name, full installation path, or
the original ESM or BA2. You can inspect the ZIP before sharing.

SCOPE AND TROUBLESHOOTING

- Direct BA2 reading supports version 1 GNRL archives with uncompressed or
  zlib-compressed files. If unsupported, extract the archive with B.A.E. and
  give the extracted folder path. This does not require re-installing the game.
- Update archives, load order, installed mod choices and in-game behavior are
  not resolved. The output is evidence for research, not final game stats.
- Keep the console open while it runs. Reading and hashing the ESM can take
  several minutes. There must be enough free disk space for the ZIP.
- If the result is too large to upload, tell us its size. We can narrow the
  extraction. Do not publish game data to a public repository without review.
- Running the launcher again chooses a new filename. A failed run deletes its
  temporary file and does not overwrite existing ZIP files.

ADVANCED COMMAND LINE

py -3 extract.py --esm "C:\path\SeventySix.esm" --curves "C:\path\SeventySix - Startup.ba2" --out "C:\path\research.zip" --game-version "your version"

The --game-version argument is optional.
