import 'package:refilc_kreta_api/client/client.dart';
import 'package:refilc_kreta_api/models/week.dart';
import 'package:refilc_kreta_api/providers/message_provider.dart';
import 'package:refilc_kreta_api/providers/grade_provider.dart';
import 'package:refilc_kreta_api/providers/exam_provider.dart';
import 'package:refilc_kreta_api/providers/homework_provider.dart';
import 'package:refilc_kreta_api/providers/absence_provider.dart';
import 'package:refilc_kreta_api/providers/timetable_provider.dart';
import 'dart:convert';
import 'package:flutter/material.dart';
import 'package:flutter/services.dart';
import 'package:provider/provider.dart';
import 'package:refilc/api/providers/database_provider.dart';
import 'package:refilc/api/providers/user_provider.dart';
import 'package:refilc_kreta_api/models/message.dart';
import 'package:share_plus/share_plus.dart';
import 'desktop_server.dart';

Future<String> snapshot(DatabaseProvider database, String id) async {
  final db = database.userQuery;
  final rows = <List<String>>[];
  void add(String section, DateTime date, String title, String subtitle,
      String body) {
    rows.add([section, date.toIso8601String(), title, subtitle, body]);
  }

  for (final m in await db.getMessages(userId: id)) {
    if (m.type != MessageType.inbox) continue;
    add(
        'Üzenetek',
        m.date,
        m.subject,
        m.author,
        [m.content, ...m.attachments.map((a) => 'Csatolmány: ${a.name}')]
            .join('\n'));
  }
  for (final g in await db.getGrades(userId: id)) {
    add(
        'Jegyek',
        g.date,
        g.subject.name,
        g.value.value == 0
            ? g.value.valueName
            : '${g.value.value}${g.value.percentage ? "%" : ""}',
        '${g.description}\n${g.teacher.name}\nSúly: ${g.value.weight}%');
  }
  for (final l
      in (await db.getLessons(userId: id)).values.expand((week) => week)) {
    if (!l.isEmpty)
      add(
          'Órarend',
          l.start,
          l.subject.name.isEmpty ? l.name : l.subject.name,
          l.room,
          '${l.teacher.name}\n${l.description}\nÓra vége: ${l.end.toIso8601String().substring(11, 16)}');
  }
  for (final h in await db.getHomework(userId: id)) {
    add('Házi feladat', h.deadline, h.subject.name, h.teacher.name, h.content);
  }
  for (final e in await db.getExams(userId: id)) {
    add('Dolgozatok', e.writeDate, e.subject.name, e.mode?.name ?? '',
        e.description);
  }
  for (final a in await db.getAbsences(userId: id)) {
    add(
        'Hiányzások',
        a.lessonStart,
        a.subject.name,
        const {
              'excused': 'Igazolt',
              'unexcused': 'Igazolatlan',
              'pending': 'Függőben'
            }[a.state.name] ??
            '',
        a.delay > 0 ? '${a.delay} perc késés' : a.teacher.name);
  }
  return jsonEncode(rows);
}

Future<void> openDesktop(BuildContext context) async {
  final users = context.read<UserProvider>();
  final id = users.id;
  if (id == null) return;
  final db = context.read<DatabaseProvider>();
  final box = context.findRenderObject() as RenderBox;
  final origin = box.localToGlobal(Offset.zero) & box.size;
  DesktopServer? server;
  try {
    final live = await showDialog<bool>(
        context: context,
        builder: (c) =>
            SimpleDialog(title: const Text('Asztali nézet'), children: [
              SimpleDialogOption(
                  onPressed: () => Navigator.pop(c, true),
                  child: const Text('USB-kapcsolat')),
              SimpleDialogOption(
                  onPressed: () => Navigator.pop(c, false),
                  child: const Text(
                      'Offline HTML mentése\nA fájl titkosítás nélkül tartalmazza a leveleidet és tanulmányi adataidat. Csak saját eszközre mentsd.')),
            ]));
    if (live == null || !context.mounted || users.id != id) return;
    final html = await rootBundle.loadString('assets/desktop/index.html');
    Future<String> data() async {
      if (!context.mounted || users.id != id)
        throw StateError('Account changed');
      final result = await snapshot(db, id);
      if (!context.mounted || users.id != id)
        throw StateError('Account changed');
      return result;
    }

    if (!live) {
      final encoded = base64Encode(utf8.encode(await data()));
      final page = html.replaceFirst('/*SNAPSHOT*/""', '"$encoded"');
      await Share.shareXFiles([
        XFile.fromData(utf8.encode(page),
            mimeType: 'text/html', name: 'Firka.html')
      ], fileNameOverrides: [
        'Firka.html'
      ], sharePositionOrigin: origin);
      return;
    }
    if (!context.mounted || users.id != id) return;
    final client = context.read<KretaClient>();
    final jobs = <String, Future<void> Function()>{
      'Üzenetek': () => context.read<MessageProvider>().fetch(),
      'Jegyek': () => context.read<GradeProvider>().fetch(),
      'Órarend': () =>
          context.read<TimetableProvider>().fetch(week: Week.current()),
      'Dolgozatok': () => context.read<ExamProvider>().fetch(),
      'Házi feladat': () => context
          .read<HomeworkProvider>()
          .fetch(from: DateTime.now().subtract(const Duration(days: 30))),
      'Hiányzások': () => context.read<AbsenceProvider>().fetch(),
    };
    DateTime? last;
    Future<String>? pending;
    final errors = <String>[];
    Future<String> update() async {
      if (!context.mounted || users.id != id || users.isDemo)
        throw StateError('Unavailable');
      errors.clear();
      if (await client.refreshLogin() != 'success' ||
          !context.mounted ||
          users.id != id) throw StateError('Login');
      await Future.wait(jobs.entries.map((entry) async {
        try {
          await entry.value();
        } catch (_) {
          errors.add(entry.key);
        }
      }));
      last = DateTime.now();
      return data();
    }

    Future<String> liveData() async {
      if (!context.mounted || users.id != id)
        throw StateError('Account changed');
      if (users.isDemo) return '{"demo":true,"rows":${await data()}}';
      final recent = last != null &&
          DateTime.now().difference(last!) < const Duration(seconds: 15);
      final rows = recent
          ? await data()
          : await (pending ??= update().whenComplete(() {
              pending = null;
            }));
      return '{"rows":$rows,"errors":${jsonEncode(errors)},"time":${jsonEncode(last?.toIso8601String())}}';
    }

    final session = await DesktopServer.start(html, liveData);
    server = session;
    if (!context.mounted) return;
    await showDialog<void>(
        context: context,
        builder: (c) => AlertDialog(
                title: Text('PIN: ${session.pin}'),
                content: const SelectableText(
                    'Csatlakoztasd USB-n a telefont, és hagyd nyitva ezt az ablakot. A gépen futtasd a megfelelő parancsot.\n\niPhone\niproxy 8765:8765\n\nAndroid\nadb forward tcp:8765 tcp:8765\n\nBöngésző\nhttp://127.0.0.1:8765'),
                actions: [
                  TextButton(
                      onPressed: () => Navigator.pop(c),
                      child: const Text('Leállítás'))
                ]));
  } catch (_) {
    if (context.mounted)
      ScaffoldMessenger.of(context).showSnackBar(
          const SnackBar(content: Text('Az asztali nézet nem indítható.')));
  } finally {
    await server?.close();
  }
}
