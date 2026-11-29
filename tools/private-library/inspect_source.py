"""Print bounded excerpts from already public source archive for feature review."""
import re
import zipfile

with zipfile.ZipFile("medlog.zip") as z:
    targets = {
        "lib/library.dart": (r"import.*zip|import.*pack|import.*book|install.*pack|class (LibraryStore|PackMeta)|downloadPack|catalogUrl|baseUrl|importLocal|importUser|localPack|importFile", 15, 65),
        "lib/screens_library.dart": (r"import.*zip|import.*book|import.*file|import.*pack|pickFiles|class (LibraryScreen|PackManagerScreen)|AppBar\(|_import|_download|_myBooks|My books", 15, 40),
        "lib/lib_user.dart": (r"import.*zip|import.*pack|import.*book|class |pickFiles|Future<", 8, 35),
        "lib/secure_kv.dart": (r".", 0, 0),
        "lib/qbank.dart": (r"download.*bank|import.*bank|catalogUrl|remoteCatalog|downloadBank|importZip", 8, 35),
        "pubspec.yaml": (r".", 0, 0),
    }
    for name,(pattern,before,after) in targets.items():
        if name not in z.namelist():
            print("MISSING",name)
            continue
        lines=z.read(name).decode("utf-8").splitlines()
        keep=set(range(min(35,len(lines))))
        for i,line in enumerate(lines):
            if re.search(pattern,line,re.I):
                keep.update(range(max(0,i-before),min(len(lines),i+after+1)))
        print("=== SOURCE",name,"LINES",len(lines),"===")
        for i in sorted(keep)[:850]:
            line=lines[i]
            if re.search(r"(ghp_|github_pat_|BEGIN (RSA |EC )?PRIVATE KEY|sk-[A-Za-z0-9]{20,})",line):
                print(f"{i+1}: [redacted]")
            else:
                print(f"{i+1}: {line}")
        print("=== END",name,"===")
