import 'message.dart';

/// Limit parallel requests and retain cached bodies on individual failures.
Future<List<Message>> loadMailbox(List rows, MessageType folder,
    List<Message> previous, Future<dynamic> Function(String) detail) async {
  final cache = {
    for (final m in previous)
      if (m.type == folder) m.id: m
  };
  final results = <int, Message>{};
  var cursor = 0;
  bool incomplete = false;
  Future<void> worker() async {
    while (cursor < rows.length) {
      final row = rows[cursor++];
      final id = row is Map ? int.tryParse('${row['azonosito']}') : null;
      if (id == null) {
        incomplete = true;
        continue;
      }
      final existing = cache[id];
      if (existing != null &&
          row is Map &&
          row['isElolvasva'] == existing.seen &&
          existing.json != null &&
          existing.content.isNotEmpty) {
        results[id] = existing;
        continue;
      }
      try {
        final data = await detail('$id').timeout(const Duration(seconds: 12));
        if (data is! Map) throw const FormatException();
        final item = Message.fromJson({...data, 'localFolder': folder.name},
            forceType: folder);
        if (item.id != id) throw const FormatException();
        results[id] = item;
      } catch (_) {
        incomplete = true;
      }
    }
  }

  await Future.wait(List.generate(4, (_) => worker()));
  if (results.isEmpty && rows.isNotEmpty)
    throw StateError('Mailbox unavailable');
  if (incomplete) {
    for (final m in cache.values) {
      results.putIfAbsent(m.id, () => m);
    }
  }
  return results.values.toList()..sort((a, b) => b.date.compareTo(a.date));
}
