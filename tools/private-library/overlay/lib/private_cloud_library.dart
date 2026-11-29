import 'dart:async';
import 'dart:convert';
import 'dart:io';
import 'package:crypto/crypto.dart';

const privateBooksRepository = 'syounis212004-sys/Medlog-Books';
const privateBooksTokenKey = 'private-cloud-library-token-v1';
const maxPrivateBookBytes = 256 * 1024 * 1024;
const _maxCatalogBytes = 1024 * 1024;
const _idle = Duration(seconds: 40);

class PrivateBook {
  final String id, title, version, sha;
  final int assetId, bytes;
  const PrivateBook._(this.id, this.title, this.version, this.sha, this.assetId, this.bytes);
  factory PrivateBook.fromJson(Map<String, dynamic> j) {
    final id = j['id'], title = j['title'], version = j['version'];
    final sha = j['sha256'], asset = j['asset_id'], bytes = j['bytes'];
    if (j.containsKey('url') || j.containsKey('download_url') ||
        id is! String || id.length > 80 || !RegExp(r'^[a-z0-9]+(?:-[a-z0-9]+)*$').hasMatch(id) ||
        title is! String || title.trim().isEmpty || title.length > 250 ||
        version is! String || version.trim().isEmpty || version.length > 64 ||
        sha is! String || !RegExp(r'^[a-f0-9]{64}$').hasMatch(sha) ||
        asset is! int || asset <= 0 || bytes is! int || bytes <= 0 || bytes > maxPrivateBookBytes) {
      throw const FormatException('Invalid private book metadata');
    }
    return PrivateBook._(id, title, version, sha, asset, bytes);
  }
}

List<PrivateBook> decodePrivateCatalog(String source) {
  final decoded = jsonDecode(source);
  if (decoded is! Map || decoded['version'] != 1 || decoded['books'] is! List) {
    throw const FormatException('Invalid private catalog');
  }
  final rows = decoded['books'] as List;
  if (rows.length > 1000) throw const FormatException('Private catalog is too large');
  final ids = <String>{};
  final books = <PrivateBook>[];
  for (final row in rows) {
    if (row is! Map<String, dynamic>) throw const FormatException('Invalid book entry');
    final book = PrivateBook.fromJson(row);
    if (!ids.add(book.id)) throw const FormatException('Duplicate book ID');
    books.add(book);
  }
  return books;
}

bool trustedAssetRedirect(Uri uri) => uri.scheme == 'https' && uri.port == 443 && uri.userInfo.isEmpty &&
    const {'release-assets.githubusercontent.com', 'objects.githubusercontent.com', 'github-releases.githubusercontent.com'}.contains(uri.host);

bool validPrivateRange(String? header, int offset, int size) {
  final m = RegExp(r'^bytes ([0-9]+)-([0-9]+)/([0-9]+)$').firstMatch(header ?? '');
  if (m == null) return false;
  final start = int.tryParse(m[1]!), end = int.tryParse(m[2]!), total = int.tryParse(m[3]!);
  return start == offset && total == size && end != null && end >= offset && end < size;
}

Future<bool> verifyPrivateBook(File file, PrivateBook book) async {
  if (!await file.exists() || await file.length() != book.bytes) return false;
  return (await sha256.bind(file.openRead()).first).toString() == book.sha;
}

class PrivateCloudException implements Exception {
  final String code;
  const PrivateCloudException(this.code);
  @override
  String toString() => code;
}

class PrivateCloudClient {
  final HttpClient _http = HttpClient()..connectionTimeout = const Duration(seconds: 20)..autoUncompress = false;
  bool _closed = false;
  void close() {
    _closed = true;
    _http.close(force: true);
  }
  Uri _api(String suffix, [Map<String,String>? query]) =>
    Uri.https('api.github.com', '/repos/$privateBooksRepository$suffix', query);

  Future<HttpClientResponse> _request(Uri uri, String token, String accept, {int offset = 0, bool redirect = false}) async {
    for (var i = 0; i < 5; i++) {
      if (_closed) throw const PrivateCloudException('cancelled');
      final req = await _http.getUrl(uri).timeout(_idle);
      req.followRedirects = false;
      req.headers.set(HttpHeaders.acceptHeader, accept);
      req.headers.set(HttpHeaders.acceptEncodingHeader, 'identity');
      req.headers.set(HttpHeaders.userAgentHeader, 'SharqMed-PrivateLibrary');
      if (i == 0) {
        req.headers.set(HttpHeaders.authorizationHeader, 'Bearer $token');
        req.headers.set('X-GitHub-Api-Version', '2022-11-28');
      }
      if (offset > 0) req.headers.set(HttpHeaders.rangeHeader, 'bytes=$offset-');
      final response = await req.close().timeout(_idle);
      if (![301,302,303,307,308].contains(response.statusCode)) return response;
      final target = response.headers.value(HttpHeaders.locationHeader);
      await response.drain<void>().timeout(_idle);
      if (!redirect || target == null) throw const PrivateCloudException('redirect');
      final next = uri.resolve(target);
      if (!trustedAssetRedirect(next)) throw const PrivateCloudException('redirect');
      uri = next; // Authorization is intentionally never forwarded to an asset CDN.
    }
    throw const PrivateCloudException('redirect');
  }

  Never _status(int code) {
    if (code == 401 || code == 403 || code == 404) throw const PrivateCloudException('access');
    throw const PrivateCloudException('network');
  }

  Future<String> _text(Uri uri, String token, String accept) async {
    final r = await _request(uri, token, accept);
    if (r.statusCode != 200) {
      await r.drain<void>().timeout(_idle);
      _status(r.statusCode);
    }
    final bytes = <int>[];
    await for (final chunk in r.timeout(_idle)) {
      if (bytes.length + chunk.length > _maxCatalogBytes) throw const FormatException('Private catalog is too large');
      bytes.addAll(chunk);
    }
    return utf8.decode(bytes);
  }

  Future<void> _checkPrivate(String token) async {
    final data = jsonDecode(await _text(_api(''), token, 'application/vnd.github+json'));
    if (data is! Map || data['private'] != true ||
        (data['full_name'] as String?)?.toLowerCase() != privateBooksRepository.toLowerCase()) {
      throw const PrivateCloudException('not-private');
    }
  }

  Future<List<PrivateBook>> catalog(String token) async {
    await _checkPrivate(token);
    return decodePrivateCatalog(await _text(_api('/contents/catalog.json', {'ref':'main'}), token, 'application/vnd.github.raw+json'));
  }

  Future<File> download(String token, PrivateBook book, Directory folder, void Function(double) progress) async {
    await _checkPrivate(token);
    await folder.create(recursive: true);
    final base = '${folder.path}/${book.id}-${book.assetId}-${book.sha}.zip';
    final ready = File(base), part = File('$base.part');
    if (await verifyPrivateBook(ready, book)) {
      progress(1);
      return ready;
    }
    if (await ready.exists()) await ready.delete();
    var offset = await part.exists() ? await part.length() : 0;
    if (offset > book.bytes) {
      await part.delete();
      offset = 0;
    }
    if (offset == book.bytes) {
      if (await verifyPrivateBook(part, book)) {
        progress(1);
        return part.rename(ready.path);
      }
      await part.delete();
      offset = 0;
    }
    progress(offset / book.bytes);
    final url = _api('/releases/assets/${book.assetId}');
    var r = await _request(url, token, 'application/octet-stream', offset: offset, redirect: true);
    if (r.statusCode == 416 && offset > 0) {
      await r.drain<void>().timeout(_idle);
      await part.delete();
      offset = 0;
      r = await _request(url, token, 'application/octet-stream', redirect: true);
    }
    if (r.statusCode != 200 && r.statusCode != 206) {
      await r.drain<void>().timeout(_idle);
      _status(r.statusCode);
    }
    if (r.statusCode == 200) offset = 0; // Server did not support Range; restart safely.
    if (r.statusCode == 206 && !validPrivateRange(r.headers.value(HttpHeaders.contentRangeHeader), offset, book.bytes)) {
      throw const PrivateCloudException('range');
    }
    if (r.contentLength > book.bytes - offset) throw const PrivateCloudException('size');
    final out = await part.open(mode: offset == 0 ? FileMode.write : FileMode.append);
    var written = offset;
    try {
      await for (final chunk in r.timeout(_idle)) {
        if (_closed) throw const PrivateCloudException('cancelled');
        if (written + chunk.length > book.bytes) throw const PrivateCloudException('size');
        await out.writeFrom(chunk);
        written += chunk.length;
        progress(written / book.bytes);
      }
      await out.flush();
    } finally {
      await out.close();
    }
    if (written != book.bytes) throw const PrivateCloudException('incomplete');
    if (!await verifyPrivateBook(part, book)) {
      await part.delete();
      throw const PrivateCloudException('hash');
    }
    return part.rename(ready.path);
  }
}
