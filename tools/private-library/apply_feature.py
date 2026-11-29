"""Apply only the private-library feature to the authoritative Flutter ZIP."""
import shutil, sys, zipfile
from pathlib import Path

ROOT=Path(__file__).resolve().parents[2]
OVERLAY=ROOT/'tools/private-library/overlay'
ARCHIVE=ROOT/'medlog.zip'
def replace_once(s,old,new):
    if s.count(old)!=1:
        raise RuntimeError('Source anchor missing or ambiguous: '+old[:100])
    return s.replace(old,new,1)

def apply(app):
    app=Path(app)
    lib=app/'lib/library.dart'
    source=lib.read_text()
    source=replace_once(source,'Future<void> importLocalBook(List<String> paths) async {','Future<void> importLocalBook(List<String> paths, {String? expectedId, bool replaceExisting = true}) async {')
    anchor="       final zip = ZipDecoder().decodeBytes(await File(path).readAsBytes());"
    # Only edit the importer segment, never another ZIP consumer.
    start=source.index('Future<void> importLocalBook(')
    end=source.index('bool _localBookImporting = false;',start)
    part=source[start:end]
    part=replace_once(part, 'final zip = ZipDecoder().decodeBytes(await File(path).readAsBytes());', '''final zip = ZipDecoder().decodeBytes(await File(path).readAsBytes());
          if (expectedId != null && (zip.files.length > 32 || zip.files.fold<int>(0, (n, f) => n + f.size) > 256 * 1024 * 1024)) {
            throw const FormatException('Cloud book is too large to import safely');
          }''')
    part=replace_once(part,"       final data = <String, Uint8List>{};","""       if (expectedId != null && id != expectedId) throw const FormatException('Cloud book ID mismatch');
      if (!replaceExisting && packs.any((p) => p.id == id || p.id == imageId)) {
        throw const FormatException('Book already installed; explicit replacement required');
      }
      final data = <String, Uint8List>{};""")
    source=source[:start]+part+source[end:]
    lib.write_text(source)
    screen=app/'lib/screens_library.dart'
    source=screen.read_text()
    source=replace_once(source,"import 'library.dart';","import 'library.dart';\nimport 'screens_private_library.dart';")
    source=replace_once(source,"              const SizedBox(height: 8),\n              if (searching) ...[", """              const SizedBox(height: 8),
              if (!searching) AppCard(child: ListTile(
                leading: Icon(Icons.cloud_download_outlined, color: theme.colorScheme.primary),
                title: m.Text(privateLibraryText(context, 'Private cloud library', 'مكتبتي السحابية الخاصة')),
                subtitle: m.Text(privateLibraryText(context, 'Download your books for offline reading', 'نزّل كتبك للقراءة دون إنترنت')),
                trailing: const Icon(AppIcons.chevronRight),
                onTap: () => Navigator.push(context, MaterialPageRoute(builder: (_) => const PrivateLibraryScreen())),
              )),
              if (searching) ...[""")
    screen.write_text(source)
    for f in OVERLAY.rglob('*'):
        if f.is_file():
            dest=app/f.relative_to(OVERLAY)
            dest.parent.mkdir(parents=True,exist_ok=True)
            shutil.copyfile(f,dest)

def pack(app):
    app=Path(app)
    changed={'lib/library.dart','lib/screens_library.dart'}
    changed.update(f.relative_to(OVERLAY).as_posix() for f in OVERLAY.rglob('*') if f.is_file())
    tmp=ARCHIVE.with_suffix('.zip.new')
    with zipfile.ZipFile(ARCHIVE) as old, zipfile.ZipFile(tmp,'w',compression=zipfile.ZIP_DEFLATED) as new:
        for info in old.infolist():
            data=(app/info.filename).read_bytes() if info.filename in changed else old.read(info.filename)
            new.writestr(info,data)
            changed.discard(info.filename)
        for path in sorted(changed):
            new.write(app/path,path)
    with zipfile.ZipFile(tmp) as z:
        assert z.testzip() is None
    tmp.replace(ARCHIVE)

if __name__=='__main__':
    if sys.argv[1]=='apply': apply(sys.argv[2])
    elif sys.argv[1]=='pack': pack(sys.argv[2])
    else: raise SystemExit('Unknown command')
