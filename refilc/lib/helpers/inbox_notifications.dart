import 'package:flutter_local_notifications/flutter_local_notifications.dart';
import 'package:refilc/api/providers/database_provider.dart';
import 'package:refilc/api/providers/status_provider.dart';
import 'dart:convert';
import 'package:refilc_kreta_api/client/api.dart';
import 'package:refilc_kreta_api/client/client.dart';

const inboxSettings = InitializationSettings(
  android: AndroidInitializationSettings('ic_notification'),
  iOS: DarwinInitializationSettings(
    requestSoundPermission: false,
    requestBadgePermission: false,
    requestAlertPermission: false,
  ),
);

bool _running = false;
Future<void> checkInbox() async {
  if (_running) return;
  _running = true;
  try {
    final db = DatabaseProvider();
    await db.init();
    final settings = await db.query.getSettings(db);
    if (!settings.notificationsEnabled ||
        !settings.notificationsMessagesEnabled) return;
    final users = await db.query.getUsers(settings);
    final user = users.user;
    if (user == null || users.isDemo) return;
    final client = KretaClient(
        settings: settings,
        user: users,
        database: db,
        status: StatusProvider(background: true));
    try {
      if (await client.refreshLogin() != 'success') return;
      final rows = await client
          .getAPI(KretaAPI.messages('beerkezett'))
          .timeout(const Duration(seconds: 12));
      if (rows is! List) return;
      final records = await db.userQuery.db.query('user_data',
          columns: ['messages'], where: 'id = ?', whereArgs: [user.id]);
      if (records.isEmpty) return;
      final sql = db.userQuery.db;
      await sql.execute(
          'CREATE TABLE IF NOT EXISTS inbox_checks (id TEXT PRIMARY KEY, ids TEXT NOT NULL)');
      final checks = await sql
          .query('inbox_checks', where: 'id = ?', whereArgs: [user.id]);
      final previous = checks.isEmpty ? null : checks.first['ids'] as String?;
      final cached = records.first['messages'] as String?;
      final known = <String>{
        if (previous != null && previous.isNotEmpty)
          ...(jsonDecode(previous) as List).cast<String>(),
        if (cached != null && cached.isNotEmpty)
          for (final m in (jsonDecode(cached) as List).whereType<Map>())
            "${m['azonosito']}",
      };
      final ids = <String>{};
      bool fresh = false;
      for (final item in rows) {
        if (item is! Map || item['azonosito'] == null) return;
        final id = "${item['azonosito']}";
        ids.add(id);
        if (!known.contains(id) && item['isElolvasva'] != true) fresh = true;
      }
      if (fresh && (known.isNotEmpty || previous == '[]' || cached == '[]')) {
        final plugin = FlutterLocalNotificationsPlugin();
        await plugin.initialize(inboxSettings);
        await plugin.show(
            user.id.hashCode & 0x7fffffff,
            'Firka',
            'Új üzeneted érkezett',
            const NotificationDetails(
              android: AndroidNotificationDetails('MESSAGES', 'Üzenetek',
                  importance: Importance.high, priority: Priority.high),
              iOS: DarwinNotificationDetails(),
            ));
      }
      await sql.rawInsert(
          'INSERT OR REPLACE INTO inbox_checks (id, ids) VALUES (?, ?)',
          [user.id, jsonEncode(ids.toList())]);
    } finally {
      client.client.close();
    }
  } finally {
    _running = false;
  }
}
