import 'dart:convert';
import 'dart:io';
import 'dart:math';

class DesktopServer {
  final HttpServer _server;
  final String pin;
  int _failures = 0;
  DesktopServer._(this._server, this.pin);

  static Future<DesktopServer> start(
      String html, Future<String> Function() data,
      {int port = 8765}) async {
    final server = await HttpServer.bind(InternetAddress.loopbackIPv4, port);
    final session = DesktopServer._(
        server, Random.secure().nextInt(100000000).toString().padLeft(8, '0'));
    server.listen((request) async {
      final response = request.response;
      response.headers.set('Cache-Control', 'no-store');
      response.headers.set('X-Frame-Options', 'DENY');
      response.headers.set('X-Content-Type-Options', 'nosniff');
      final host = '127.0.0.1:${server.port}';
      try {
        if (request.headers.value('host') != host || request.method != 'GET') {
          response.statusCode = 403;
        } else if (request.uri.path == '/') {
          response.headers.contentType = ContentType.html;
          response.write(html);
        } else if (request.uri.path != '/data') {
          response.statusCode = 404;
        } else if (session._failures >= 5 ||
            request.headers.value('x-firka-pin') != session.pin) {
          session._failures++;
          response.statusCode = 403;
        } else {
          response.headers.contentType = ContentType.json;
          response.add(utf8.encode(await data()));
        }
      } catch (_) {
        response.statusCode = 503;
      } finally {
        await response.close();
      }
    });
    return session;
  }

  int get port => _server.port;
  Future<void> close() async {
    await _server.close(force: true);
  }
}
