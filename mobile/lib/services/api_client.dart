import 'dart:convert';
import 'package:http/http.dart' as http;
import '../models/story_models.dart';

class ApiException implements Exception {
  const ApiException(this.statusCode, this.message);
  final int statusCode;
  final String message;

  @override
  String toString() => 'HTTP $statusCode: $message';
}

class AudioVerseApi {
  AudioVerseApi({
    http.Client? client,
    this.timeout = const Duration(seconds: 10),
  }) : _client = client ?? http.Client();

  final http.Client _client;
  final Duration timeout;

  static const String baseUrl = String.fromEnvironment(
    'API_BASE',
    defaultValue: 'http://10.0.2.2:8765',
  );
  static const Map<String, String> _headers = {
    'Content-Type': 'application/json',
    // NOT identity authentication; demo-only. Production auth uses Bearer token.
    'X-Demo-Actor': 'demo-local',
  };

  Future<dynamic> _request(
    String path, {
    Map<String, dynamic>? post,
    Map<String, dynamic>? put,
  }) async {
    final url = Uri.parse('$baseUrl$path');
    final Future<http.Response> future;
    if (put != null) {
      future = _client.put(url, headers: _headers, body: jsonEncode(put));
    } else if (post != null) {
      future = _client.post(url, headers: _headers, body: jsonEncode(post));
    } else {
      future = _client.get(url, headers: _headers);
    }
    final response = await future.timeout(timeout);
    if (response.statusCode < 200 || response.statusCode >= 300) {
      throw ApiException(
        response.statusCode,
        utf8.decode(response.bodyBytes),
      );
    }
    return jsonDecode(utf8.decode(response.bodyBytes));
  }

  Future<List<StorySummary>> catalog() async {
    final data = await _request('/api/v1/catalog') as List<dynamic>;
    return data
        .map((e) => StorySummary.fromJson(e as Map<String, dynamic>))
        .toList();
  }

  Future<StoryRun> begin(String storyId) async => StoryRun.fromJson(
    await _request('/api/v1/runs', post: {'story_id': storyId})
        as Map<String, dynamic>,
  );

  Future<StoryRun> getRun(String runId) async => StoryRun.fromJson(
    await _request('/api/v1/runs/$runId') as Map<String, dynamic>,
  );

  Future<List<StoryRun>> continueListening() async {
    final data =
        await _request('/api/v1/me/continue-listening') as List<dynamic>;
    return data
        .map((e) => StoryRun.fromJson(e as Map<String, dynamic>))
        .toList();
  }

  Future<StoryRun> saveProgress(
    StoryRun run, {
    required int positionMs,
    required double playbackSpeed,
  }) async => StoryRun.fromJson(
    await _request(
          '/api/v1/runs/${run.id}/progress',
          post: {
            'scene_id': run.scene.id,
            'position_ms': positionMs,
            'playback_speed': playbackSpeed,
          },
        )
        as Map<String, dynamic>,
  );

  Future<StoryRun> choose(
    StoryRun run,
    String choiceId,
    String idempotencyKey,
  ) async => StoryRun.fromJson(
    await _request(
          '/api/v1/runs/${run.id}/choices',
          post: {
            'choice_id': choiceId,
            'expected_version': run.version,
            'idempotency_key': idempotencyKey,
          },
        )
        as Map<String, dynamic>,
  );

  Future<OfflineSceneLease> createOfflineLease(
    String workId,
    String sceneId,
  ) async => OfflineSceneLease.fromJson(
    await _request(
          '/api/v1/downloads/leases',
          post: {'work_id': workId, 'scene_id': sceneId},
        )
        as Map<String, dynamic>,
  );

  Future<bool> validateOfflineLease(String leaseId) async {
    final data =
        await _request('/api/v1/downloads/leases/$leaseId/validate')
            as Map<String, dynamic>;
    return (data['valid'] as bool?) ?? false;
  }

  Future<Set<String>> followedWorkIds() async {
    final data = await _request('/api/v1/me/library') as List<dynamic>;
    return data
        .map((e) => (e as Map<String, dynamic>)['work_id'] as String)
        .toSet();
  }

  Future<bool> setWorkFollow(String workId, {required bool followed}) async {
    final data =
        await _request(
              '/api/v1/me/library/$workId',
              post: {'followed': followed},
            )
            as Map<String, dynamic>;
    return (data['followed'] as bool?) ?? followed;
  }

  Future<StoryRun> passiveNext(StoryRun run, String idempotencyKey) async =>
      StoryRun.fromJson(
        await _request(
              '/api/v1/runs/${run.id}/passive-next',
              post: {
                'expected_version': run.version,
                'idempotency_key': idempotencyKey,
              },
            )
            as Map<String, dynamic>,
      );

  Future<StoryRun> forkRun(
    String runId, {
    required int targetVersion,
  }) async => StoryRun.fromJson(
    await _request(
          '/api/v1/runs/$runId/fork',
          post: {'target_version': targetVersion},
        )
        as Map<String, dynamic>,
  );

  Future<bool> setAnalyticsOptOut(bool optOut) async {
    final data =
        await _request(
              '/api/v1/me/privacy/analytics',
              put: {'analytics_opt_out': optOut},
            )
            as Map<String, dynamic>;
    return (data['analytics_opt_out'] as bool?) ?? optOut;
  }

  Future<void> recordTelemetryEvent(
    String eventType, {
    String? workId,
    String? editionId,
    String? sceneId,
  }) async {
    await _request(
      '/api/v1/telemetry/events',
      post: {
        'event_type': eventType,
        'platform': 'android',
        'app_version': '0.1.0',
        'work_id': ?workId,
        'edition_id': ?editionId,
        'scene_id': ?sceneId,
      },
    );
  }

  Future<ContentReportReceipt> submitContentReport({
    required String workId,
    String? editionId,
    required String category,
    required String reason,
  }) async => ContentReportReceipt.fromJson(
    await _request(
          '/api/v1/reports',
          post: {
            'work_id': workId,
            'edition_id': ?editionId,
            'category': category,
            'reason': reason,
          },
        )
        as Map<String, dynamic>,
  );

  Future<AudiobookDetail> getAudiobook(String workId) async =>
      AudiobookDetail.fromJson(
        await _request('/api/v1/audiobooks/$workId') as Map<String, dynamic>,
      );

  Future<List<DivergenceBranch>> listDivergences(String workId) async {
    final data =
        await _request('/api/v1/audiobooks/$workId/divergences')
            as List<dynamic>;
    return data
        .map((e) => DivergenceBranch.fromJson(e as Map<String, dynamic>))
        .toList();
  }

  Future<DivergenceBranch> divergeAudiobook({
    required String workId,
    required String chapterId,
    required int positionMs,
    required String userPrompt,
    required String idempotencyKey,
    String? parentDivergenceId,
    bool useLiveLlm = true,
  }) async => DivergenceBranch.fromJson(
    await _request(
          '/api/v1/audiobooks/$workId/diverge',
          post: {
            'chapter_id': chapterId,
            'position_ms': positionMs,
            'user_prompt': userPrompt,
            'idempotency_key': idempotencyKey,
            'parent_divergence_id': ?parentDivergenceId,
            'use_live_llm': useLiveLlm,
          },
        )
        as Map<String, dynamic>,
  );

  String sceneAudioUrl(String sceneId) => '$baseUrl/api/v1/audio/$sceneId.mp3';

  String resolveMediaUrl(String relativeOrFullUrl) =>
      relativeOrFullUrl.startsWith('http')
      ? relativeOrFullUrl
      : '$baseUrl$relativeOrFullUrl';

  void dispose() => _client.close();
}
