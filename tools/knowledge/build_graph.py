#!/usr/bin/env python3
"""Build the official Graphify code index from the authoritative Medlog ZIP."""
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import shutil
import stat
import subprocess
import tempfile
import zipfile

ROOT = Path(__file__).resolve().parents[2]
ARCHIVE = ROOT / "medlog.zip"
OUT = ROOT / "graphify-out"
VERSION = "0.9.121"
CODE = {".dart", ".kt", ".kts", ".java", ".swift", ".m", ".mm", ".h", ".c", ".cpp", ".py", ".sh", ".js", ".ts", ".tsx", ".jsx", ".sql", ".gradle", ".xml", ".yaml", ".yml", ".toml", ".md", ".arb"}
SKIP = {".git", ".dart_tool", ".gradle", ".idea", "build", "node_modules", ".venv", "Pods", "signing", "secrets", "credentials", "graphify-out", ".claude", ".codex", ".agents", "__pycache__", "__MACOSX"}
SENSITIVE = {"key.properties", "local.properties", "google-services.json", "googleservice-info.plist", "service-account.json", "credentials.json"}
def allowed(path):
    return not any(x.lower() in {s.lower() for s in SKIP} or x.lower().startswith(".env") for x in path.parts) and path.name.lower() not in SENSITIVE and not any(w in path.name.lower() for w in ("secret", "credential", "private_key", "private-key")) and path.suffix.lower() in CODE

def main():
    if subprocess.check_output(["graphify", "--version"], text=True).strip() != "graphify " + VERSION:
        raise SystemExit("Install graphifyy==" + VERSION)
    with tempfile.TemporaryDirectory(prefix="medlog-graphify-") as tmp:
        stage = Path(tmp)
        inventory = []
        with zipfile.ZipFile(ARCHIVE) as z:
            candidates = []
            for item in z.infolist():
                p = PurePosixPath(item.filename)
                if p.is_absolute() or ".." in p.parts or "\\" in item.filename or stat.S_ISLNK(item.external_attr >> 16):
                    raise ValueError("Unsafe archive entry")
                if p.name == "pubspec.yaml" and not any(x in SKIP for x in p.parts):
                    candidates.append(p.parent)
            if not candidates:
                raise ValueError("No Flutter project found in medlog.zip")
            depth = min(len(x.parts) for x in candidates)
            roots = sorted(set(x for x in candidates if len(x.parts) == depth))
            if len(roots) != 1:
                raise ValueError("Ambiguous Flutter project roots")
            app = roots[0]
            for item in z.infolist():
                p = PurePosixPath(item.filename)
                if item.is_dir() or not p.is_relative_to(app):
                    continue
                rel = p.relative_to(app)
                if not allowed(rel):
                    continue
                target = stage / "source" / Path(*rel.parts)
                target.parent.mkdir(parents=True, exist_ok=True)
                with z.open(item) as src, target.open("wb") as dst:
                    shutil.copyfileobj(src, dst)
                inventory.append({"path": target.relative_to(stage).as_posix(), "archive_path": item.filename})
        for folder in (".github/workflows", "library"):
            for p in sorted((ROOT / folder).rglob("*")):
                if not p.is_file() or p.is_symlink() or not allowed(p.relative_to(ROOT)):
                    continue
                target = stage / p.relative_to(ROOT)
                target.parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(p, target)
                inventory.append({"path": target.relative_to(stage).as_posix(), "repository_path": p.relative_to(ROOT).as_posix()})
        dart_count = sum(x["path"].endswith(".dart") for x in inventory)
        if not dart_count:
            raise ValueError("No Dart files extracted")
        env = dict(os.environ, GRAPHIFY_VIZ_NODE_LIMIT="20000")
        subprocess.run(["graphify", "update", "."], cwd=stage, env=env, check=True)
        generated = stage / "graphify-out"
        if not (generated / "graph.html").is_file():
            subprocess.run(["graphify", "export", "html", "--node-limit", "20000"], cwd=stage, env=env, check=True)
        data = json.loads((generated / "graph.json").read_text())
        nodes = data["nodes"]
        edges = data.get("links", data.get("edges", []))
        if not nodes or not edges or not any(".dart" in str(n.get("source_file", "")) for n in nodes):
            raise ValueError("Graph missing nodes, edges, or Dart provenance")
        ids = {n["id"] for n in nodes}
        if any(e["source"] not in ids or e["target"] not in ids for e in edges):
            raise ValueError("Dangling graph edges")
        for name in ("graph.json", "graph.html", "GRAPH_REPORT.md"):
            if not (generated / name).is_file() or not (generated / name).stat().st_size:
                raise ValueError("Missing output: " + name)
        OUT.mkdir(exist_ok=True)
        for name in ("graph.json", "graph.html", "GRAPH_REPORT.md"):
            shutil.copyfile(generated / name, OUT / name)
        with ARCHIVE.open("rb") as f:
            digest = hashlib.file_digest(f, "sha256").hexdigest()
        manifest = {"graphify_version": VERSION, "source_commit": subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip(), "medlog_zip_sha256": digest, "archive_root": str(app), "dart_files_staged": dart_count, "files_staged": len(inventory), "nodes": len(nodes), "edges": len(edges), "scope": "static code analysis; binary assets, secrets, generated dependencies and semantic document extraction excluded", "files": inventory}
        (OUT / "MEDLOG_MANIFEST.json").write_text(json.dumps(manifest, indent=2, ensure_ascii=False) + "\n")
        subprocess.run(["graphify", "query", "Flutter application Dart", "--budget", "600"], cwd=ROOT, check=True)
        print(json.dumps({k:v for k,v in manifest.items() if k != "files"}, indent=2))

if __name__ == "__main__":
    main()
