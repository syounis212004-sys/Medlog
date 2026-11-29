import 'dart:convert';
import 'dart:io';
import 'package:crypto/crypto.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:medlog/library.dart';
import 'package:medlog/private_cloud_library.dart';

Map<String, dynamic> entry({String id = 'clinical-notes', int bytes = 3}) => {
  'id': id, 'title': 'Clinical notes', 'version': '1.0.0',
  'asset_id': 123, 'bytes': bytes, 'sha256': 'a' * 64,
};
String catalog(List<Map<String, dynamic>> books) => jsonEncode({'version': 1, 'books': books});

void main() {
  TestWidgetsFlutterBinding.ensureInitialized();
  test('catalog supports empty and valid books', () {
    expect(decodePrivateCatalog(catalog([])), isEmpty);
    final book = decodePrivateCatalog(catalog([entry()])).single;
    expect(book.id, 'clinical-notes');
    expect(book.assetId, 123);
  });
  test('catalog rejects duplicate IDs, paths, missing hashes, URLs, and oversized entries', () {
    expect(() => decodePrivateCatalog(catalog([entry(), entry()])), throwsFormatException);
    expect(() => decodePrivateCatalog(catalog([entry(id: '../bad')])), throwsFormatException);
    expect(() => decodePrivateCatalog(catalog([entry()..remove('sha256')])), throwsFormatException);
    expect(() => decodePrivateCatalog(catalog([entry()..['url'] = 'https://example.com/file'])), throwsFormatException);
    expect(() => decodePrivateCatalog(catalog([entry(bytes: maxPrivateBookBytes + 1)])), throwsFormatException);
  });
  test('only HTTPS GitHub asset redirect hosts are allowed', () {
    expect(trustedAssetRedirect(Uri.parse('https://release-assets.githubusercontent.com/file')), isTrue);
    for (final u in ['http://release-assets.githubusercontent.com/file', 'https://evil.example/file', 'https://release-assets.githubusercontent.com.evil.example/a', 'https://user@release-assets.githubusercontent.com/a', 'https://release-assets.githubusercontent.com:444/a']) {
      expect(trustedAssetRedirect(Uri.parse(u)), isFalse);
    }
  });
  test('resume requires the correct start and total size', () {
    expect(validPrivateRange('bytes 4-9/10', 4, 10), isTrue);
    expect(validPrivateRange('bytes 0-9/10', 4, 10), isFalse);
    expect(validPrivateRange('bytes 4-9/11', 4, 10), isFalse);
    expect(validPrivateRange('bytes 4-10/10', 4, 10), isFalse);
  });
  test('file verification rejects wrong hash and size', () async {
    final dir = await Directory.systemTemp.createTemp('private-hash-test');
    addTearDown(() => dir.delete(recursive: true));
    final file = await File('${dir.path}/test.zip').writeAsBytes([1, 2, 3]);
    final hash = sha256.convert([1,2,3]).toString();
    final book = PrivateBook.fromJson(entry()..['sha256'] = hash);
    expect(await verifyPrivateBook(file, book), isTrue);
    await file.writeAsBytes([3, 2, 1]);
    expect(await verifyPrivateBook(file, book), isFalse);
    await file.writeAsBytes([1, 2]);
    expect(await verifyPrivateBook(file, book), isFalse);
  });
  test('cloud import rejects mismatched ID or a conflicting installed book before writes', () async {
    final dir = await Directory.systemTemp.createTemp('private-import-test');
    addTearDown(() => dir.delete(recursive: true));
    final store = LibraryStore();
    await store.init(dir);
    final manifest = await File('${dir.path}/clinical-notes.local.json').writeAsString(jsonEncode({
      'version': 1, 'packs': [
        {'id': 'clinical-notes', 'kind': 'book', 'images': {'id': 'clinical-notes-images', 'kind': 'images', 'for': 'clinical-notes'}}
      ]
    }));
    await expectLater(store.importLocalBook([manifest.path], expectedId: 'different'), throwsFormatException);
    expect(store.packs, isEmpty);
    store.packs.add(const PackMeta(id:'clinical-notes', title:'My local book', kind:'book'));
    await expectLater(store.importLocalBook([manifest.path], expectedId:'clinical-notes', replaceExisting:false), throwsFormatException);
    expect(store.packs.single.title, 'My local book');
  });
}
