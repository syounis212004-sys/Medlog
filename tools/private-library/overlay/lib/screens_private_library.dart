import 'dart:convert';
import 'dart:io';
import 'package:flutter/material.dart';
import 'library.dart';
import 'private_cloud_library.dart';
import 'secure_kv.dart';

String privateLibraryText(BuildContext c, String en, String ar) =>
    Directionality.of(c) == TextDirection.rtl ? ar : en;

class PrivateLibraryScreen extends StatefulWidget {
  const PrivateLibraryScreen({super.key});
  @override
  State<PrivateLibraryScreen> createState() => _PrivateLibraryScreenState();
}

class _PrivateLibraryScreenState extends State<PrivateLibraryScreen> {
  List<PrivateBook> _books = const [];
  Map<String, String> _receipts = {};
  bool _busy = false, _connected = false, _importing = false;
  String? _error, _downloading;
  double _progress = 0;
  PrivateCloudClient? _active;
  String t(String en, String ar) => privateLibraryText(context, en, ar);
  Directory get _folder => Directory('${library.dir.path}/.private-cloud');
  File get _receiptFile => File('${_folder.path}/receipts.json');

  @override
  void initState() {
    super.initState();
    WidgetsBinding.instance.addPostFrameCallback((_) { if (mounted) _refresh(); });
  }
  @override
  void dispose() {
    _active?.close();
    super.dispose();
  }

  String _message(Object e) {
    if (e is PrivateCloudException) {
      switch (e.code) {
        case 'access': return t('Access denied or private catalog not found. Check the token and repository.', 'تعذر الوصول إلى الفهرس الخاص. تحقق من مفتاح الوصول والمستودع.');
        case 'not-private': return t('The books repository must be private.', 'يجب أن يكون مستودع الكتب خاصًا.');
        case 'hash': case 'size': return t('Book verification failed. Nothing was imported.', 'فشل التحقق من الكتاب. لم يُستورد شيء.');
        case 'cancelled': return t('Download paused. Tap Download again to resume.', 'تم إيقاف التنزيل. اضغط التنزيل للاستكمال.');
        case 'incomplete': case 'range': return t('Download incomplete. Try again to resume.', 'التنزيل غير مكتمل. حاول مجددًا للاستكمال.');
      }
    }
    if (e is FormatException) return t('Invalid book or catalog. Nothing was imported.', 'الكتاب أو الفهرس غير صالح. لم يُستورد شيء.');
    return t('Connection or storage failed. Try again.', 'تعذر الاتصال أو التخزين. حاول مرة أخرى.');
  }

  Future<Map<String,String>> _readReceipts() async {
    try {
      final j = jsonDecode(await _receiptFile.readAsString());
      if (j is Map) return j.map((k,v) => MapEntry(k.toString(),v.toString()));
    } catch (_) {}
    return {};
  }

  Future<void> _refresh({String? candidate}) async {
    if (_busy) return;
    setState(() { _busy = true; _error = null; });
    final client = PrivateCloudClient();
    _active = client;
    try {
      final token = candidate ?? await SecureKv.read(privateBooksTokenKey);
      if (token == null || token.trim().isEmpty) {
        if (mounted) setState(() { _connected = false; _books = const []; });
        return;
      }
      final books = await client.catalog(token);
      if (candidate != null && !await SecureKv.write(privateBooksTokenKey, candidate)) {
        throw const PrivateCloudException('storage');
      }
      final receipts = library.ready ? await _readReceipts() : <String,String>{};
      if (mounted) setState(() { _connected = true; _books = books; _receipts = receipts; });
    } catch (e) {
      if (mounted) setState(() { _error = _message(e); });
    } finally {
      client.close();
      _active = null;
      if (mounted) setState(() { _busy = false; });
    }
  }

  Future<void> _connect() async {
    final controller = TextEditingController();
    final token = await showDialog<String>(
      context: context,
      builder: (c) => AlertDialog(
        title: Text(t('Private library access', 'اتصال المكتبة الخاصة')),
        content: SingleChildScrollView(child: Column(mainAxisSize: MainAxisSize.min, crossAxisAlignment: CrossAxisAlignment.stretch, children: [
          const Text(privateBooksRepository),
          const SizedBox(height: 12),
          Text(t('Use a repository-specific GitHub fine-grained token with Contents: read. It is stored only on this device.', 'استخدم مفتاح GitHub مخصصًا للمستودع بصلاحية قراءة المحتويات فقط. يُحفظ على هذا الجهاز فقط.')),
          const SizedBox(height: 12),
          TextField(controller: controller, obscureText: true, autocorrect: false, enableSuggestions: false, decoration: InputDecoration(labelText: t('Access token', 'مفتاح الوصول'))),
        ])),
        actions: [
          TextButton(onPressed: () => Navigator.pop(c), child: Text(t('Cancel', 'إلغاء'))),
          FilledButton(onPressed: () => Navigator.pop(c, controller.text.trim()), child: Text(t('Connect', 'اتصال'))),
        ],
      ),
    );
    controller.dispose();
    if (mounted && token != null && token.isNotEmpty) await _refresh(candidate: token);
  }

  Future<void> _disconnect() async {
    await SecureKv.delete(privateBooksTokenKey);
    if (!mounted) return;
    if (await SecureKv.read(privateBooksTokenKey) != null) {
      if (mounted) setState(() { _error = t('Could not remove the token.', 'تعذر حذف مفتاح الوصول.'); });
      return;
    }
    if (mounted) setState(() { _connected = false; _books = const []; _error = null; });
  }

  Future<void> _download(PrivateBook book) async {
    if (_busy || !library.ready) return;
    final installed = library.pack(book.id) != null;
    if (installed) {
      final go = await showDialog<bool>(context: context, builder: (c) => AlertDialog(
        title: Text(t('Replace installed book?', 'استبدال الكتاب الموجود؟')),
        content: Text(t('Only this book will be replaced after verification. Keep a backup if you have important notes; article identifiers may change between versions.', 'سيُستبدل هذا الكتاب فقط بعد التحقق. احتفظ بنسخة احتياطية إذا كانت لديك ملاحظات مهمة؛ قد تتغير معرّفات المقالات بين الإصدارات.')),
        actions: [TextButton(onPressed: () => Navigator.pop(c,false), child: Text(t('Cancel','إلغاء'))), FilledButton(onPressed: () => Navigator.pop(c,true), child: Text(t('Replace','استبدال')))],
      ));
      if (go != true || !mounted || _busy) return;
    }
    setState(() { _busy = true; _error = null; _downloading = book.id; _progress = 0; });
    final client = PrivateCloudClient();
    _active = client;
    try {
      final token = await SecureKv.read(privateBooksTokenKey);
      if (token == null || token.isEmpty) throw const PrivateCloudException('access');
      final zip = await client.download(token, book, _folder, (value) {
        if (mounted && (value - _progress >= 0.005 || value == 1 || value < _progress)) setState(() => _progress = value);
      });
      if (!mounted) return;
      setState(() => _importing = true);
      await library.importLocalBook([zip.path], expectedId: book.id, replaceExisting: installed);
      // Receipt failure must not turn a completed import into a reported failure.
      try {
        final receipts = await _readReceipts();
        receipts[book.id] = book.sha;
        final temp = File('${_receiptFile.path}.tmp');
        await temp.writeAsString(jsonEncode(receipts), flush: true);
        await temp.rename(_receiptFile.path);
        if (mounted) setState(() => _receipts = receipts);
      } catch (_) {}
      try { await zip.delete(); } catch (_) {}
      if (mounted) ScaffoldMessenger.of(context).showSnackBar(SnackBar(content: Text(t('Book available offline in My books.', 'أصبح الكتاب متاحًا دون إنترنت في كتبي.'))));
    } catch (e) {
      if (mounted) setState(() { _error = _message(e); });
    } finally {
      client.close();
      _active = null;
      if (mounted) setState(() { _busy = false; _importing = false; _downloading = null; });
    }
  }

  @override
  Widget build(BuildContext context) {
    final colors = Theme.of(context).colorScheme;
    return PopScope(
      canPop: !_busy,
      child: Scaffold(
        appBar: AppBar(title: Text(t('Private cloud library', 'مكتبتي السحابية الخاصة')), actions: [
          IconButton(tooltip: t('Refresh', 'تحديث'), onPressed: _busy ? null : () => _refresh(), icon: const Icon(Icons.refresh)),
        ]),
        body: SafeArea(child: Center(child: ConstrainedBox(
          constraints: const BoxConstraints(maxWidth: 720),
          child: ListView(padding: const EdgeInsets.all(16), children: [
            Card(child: Padding(padding: const EdgeInsets.all(16), child: Column(crossAxisAlignment: CrossAxisAlignment.stretch, children: [
              Row(children: [
                Icon(Icons.lock_outline, color: colors.primary),
                const SizedBox(width: 12),
                Expanded(child: Text(_connected ? t('Connected to your private repository','متصل بمستودعك الخاص') : t('Your books, only on your devices','كتبك على أجهزتك فقط'), style: Theme.of(context).textTheme.titleMedium)),
              ]),
              const SizedBox(height: 8),
              Text(t('Downloaded books stay available offline. Your token never leaves your device except for GitHub authentication.', 'تتوفر الكتب المنزلة دون إنترنت. لا يُرسل مفتاحك إلا إلى GitHub للمصادقة.')),
              const SizedBox(height: 12),
              Wrap(spacing: 8, runSpacing: 8, children: [
                FilledButton.tonalIcon(onPressed: _busy ? null : _connect, icon: const Icon(Icons.key), label: Text(_connected ? t('Change token','تغيير المفتاح') : t('Connect','اتصال'))),
                if (_connected) OutlinedButton(onPressed: _busy ? null : _disconnect, child: Text(t('Disconnect','قطع الاتصال'))),
              ]),
            ]))),
            if (_busy && _downloading == null) const LinearProgressIndicator(),
            if (_error != null) Padding(padding: const EdgeInsets.symmetric(vertical: 12), child: Text(_error!, style: TextStyle(color: colors.error))),
            if (_connected && _books.isEmpty && !_busy) Padding(padding: const EdgeInsets.all(16), child: Text(t('No published books yet.','لا توجد كتب منشورة بعد.'))),
            for (final b in _books) Card(child: Padding(padding: const EdgeInsets.all(12), child: Column(crossAxisAlignment: CrossAxisAlignment.stretch, children: [
              ListTile(contentPadding: EdgeInsets.zero, leading: Icon(Icons.menu_book_outlined, color: colors.primary), title: Text(b.title), subtitle: Text('${b.version} · ${(b.bytes / 1048576).toStringAsFixed(1)} MB')),
              if (library.pack(b.id) != null) Text(_receipts.containsKey(b.id) && _receipts[b.id] != b.sha ? t('Update available','يتوفر تحديث') : t('Installed on this device','مثبت على هذا الجهاز')),
              if (_downloading == b.id) ...[
                LinearProgressIndicator(value: _importing ? null : _progress),
                const SizedBox(height: 8),
                Text(_importing ? t('Importing verified book…','جارٍ استيراد الكتاب بعد التحقق…') : '${(_progress * 100).round()}%'),
                if (!_importing) OutlinedButton(onPressed: () => _active?.close(), child: Text(t('Pause download','إيقاف التنزيل مؤقتًا'))),
              ] else FilledButton.tonalIcon(
                onPressed: _busy ? null : () => _download(b),
                icon: Icon(library.pack(b.id) == null ? Icons.download : Icons.update),
                label: Text(library.pack(b.id) == null ? t('Download','تنزيل') : t('Update / replace','تحديث / استبدال')),
              ),
            ]))),
          ]),
        ))),
      ),
    );
  }
}
