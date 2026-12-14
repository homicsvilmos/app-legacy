import '../refilc_kreta_api/lib/models/mailbox.dart';
import '../refilc_kreta_api/lib/models/message.dart';

Future<void> main() async {
  final rows = List.generate(15, (i) => {'azonosito': i});
  int active = 0, peak = 0;
  Future<Map> detail(String id) async {
    active++;
    if (active > peak) peak = active;
    await Future<void>.delayed(const Duration(milliseconds: 1));
    active--;
    if (id == '2') throw StateError('offline');
    return {
      'azonosito': id,
      'uzenet': {
        'azonosito': id,
        'kuldesDatum': '2026-03-03',
        'szoveg': null,
        'cimzettLista': [{}]
      }
    };
  }

  final cached = Message.fromJson({
    'azonosito': 2,
    'uzenet': {'azonosito': 20, 'szoveg': 'old'}
  }, forceType: MessageType.inbox);
  final result = await loadMailbox(rows, MessageType.inbox, [cached], detail);
  assert(result.length == 15 && peak == 4);
  assert(result.singleWhere((m) => m.id == 2).content == 'old');
  assert(Message.fromJson(result.first.json!).type == MessageType.inbox);
  assert((await loadMailbox([], MessageType.inbox, result, detail)).isEmpty);
  try {
    await loadMailbox([rows[2]], MessageType.inbox, result, detail);
    throw 'Expected failure';
  } on StateError {/* Caller retains its current mailbox. */}
}
