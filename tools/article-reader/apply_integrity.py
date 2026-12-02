"""Stage the first reader integrity fixes on the verified source, not the live release."""
import argparse
import hashlib
import zipfile
from pathlib import Path

BASE_SHA = "92f3b3c3ae6a44f003a31da696d9bf2466dbc92926759c7f74df79e397e81303"
TEST = "test/article_content_integrity_test.dart"


def verify_base(archive):
    if hashlib.sha256(archive.read_bytes()).hexdigest() != BASE_SHA:
        raise RuntimeError("Unexpected source archive; re-review before applying fixes")


def replace_once(text, old, new):
    if text.count(old) != 1:
        raise RuntimeError("Expected exactly one source anchor")
    return text.replace(old, new, 1)


def apply(root, archive):
    verify_base(archive)
    parser = root / "lib/book_text.dart"
    tidy = root / "lib/book_tidy.dart"
    with zipfile.ZipFile(archive) as z:
        for path in (parser, tidy):
            if path.read_bytes() != z.read(path.relative_to(root).as_posix()):
                raise RuntimeError(f"Unexpected extracted source: {path}")
    original = parser.read_text(encoding="utf-8")
    start = original.index("  var lines = [for (final l in text.split")
    end = original.index("  // are the lines wrapped", start)
    updated = replace_once(original, original[start:end], """  // Repeated clinical lines may belong to different contexts. Never deduplicate them.
  // Without page metadata, a standalone number may be a clinical value.
  final lines = [for (final l in text.split('\\n')) l.trimRight()];

""")
    # No extraction metadata can distinguish a page number from a clinical value.
    updated = replace_once(updated, "final RegExp _pageNo = RegExp(r'^(page\\s+)?\\d{1,4}$', caseSensitive: false);\n", "")
    # Hard hyphens can carry clinical meaning; preserve them at line breaks.
    updated = replace_once(updated, "body.substring(0, body.length - 1) + n", "body + n")
    updated = replace_once(updated, "buf.substring(0, buf.length - 1) + s; // word split by the line end", "buf + s; // preserve an ambiguous hard hyphen")
    start = updated.index("/// A long paragraph cut at sentence ends")
    end = updated.index("final RegExp _emphasis", start)
    updated = replace_once(updated, updated[start:end], """/// Preserve the original paragraph; Flutter wraps it at the available width.
List<String> splitLongParagraph(String text, {int max = 330, int minLong = 420}) => [text];

""")
    original_tidy = tidy.read_text(encoding="utf-8")
    tail = original_tidy.index("LibArticle tidyBookArticle(")
    new_tidy = """import 'library.dart';

const String kMarginHeading = 'Key facts and margin notes';

/// Extraction does not provide reliable duplicate or continuation metadata.
/// Keep source order, text and tables; do not merge clinical contexts.
List<LibSection> tidyBookSections(List<LibSection> src) => [...src];

""" + original_tidy[tail:]
    parser.write_text(updated, encoding="utf-8")
    tidy.write_text(new_tidy, encoding="utf-8")


def pack(root, archive, output):
    verify_base(archive)
    if output.resolve() == archive.resolve():
        raise RuntimeError("Refusing to overwrite the authoritative source")
    changed = {"lib/book_text.dart", "lib/book_tidy.dart"}
    with zipfile.ZipFile(archive) as old, zipfile.ZipFile(output, "w") as new:
        for entry in old.infolist():
            payload = (root / entry.filename).read_bytes() if entry.filename in changed else old.read(entry)
            new.writestr(entry, payload)
        if TEST not in old.namelist():
            new.write(root / TEST, TEST, compress_type=zipfile.ZIP_DEFLATED)
    with zipfile.ZipFile(output) as z:
        if z.testzip() is not None:
            raise RuntimeError("Candidate archive failed integrity check")
    print("Candidate SHA-256:", hashlib.sha256(output.read_bytes()).hexdigest())


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("action", choices=["apply", "pack"])
    p.add_argument("root", type=Path)
    p.add_argument("archive", type=Path)
    p.add_argument("--output", type=Path)
    args = p.parse_args()
    if args.action == "apply":
        apply(args.root, args.archive)
    else:
        if args.output is None:
            p.error("--output is required for pack")
        pack(args.root, args.archive, args.output)
