import 'dart:io';
import '../refilc_mobile_ui/lib/pages/messages/desktop_server.dart';

Future<void> main() async {
  final session = await DesktopServer.start(
    await File('refilc/assets/desktop/index.html').readAsString(),
    () async =>
        '[["Üzenetek","2026-01-03T08:30","Árvíz","Teszt","<img src=x>Olvasás"]]',
    port: 0,
  );
  print('${session.port} ${session.pin}');
  await stdin.first;
  await session.close();
}
