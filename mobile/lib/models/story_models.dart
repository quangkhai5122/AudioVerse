class StorySummary {
  const StorySummary({
    required this.id,
    required this.title,
    required this.description,
    required this.genre,
    this.mode = 'interactive',
    this.supportsPauseDiverge = false,
    this.chaptersCount = 0,
    this.attribution = 'Tác phẩm gốc AudioVerse · Giọng tổng hợp kỹ thuật (eSpeak)',
    this.voiceLabel = 'synthetic_tts',
  });

  final String id;
  final String title;
  final String description;
  final String genre;
  final String mode;
  final bool supportsPauseDiverge;
  final int chaptersCount;
  final String attribution;
  final String voiceLabel;

  bool get isAudiobook => mode == 'audiobook';

  factory StorySummary.fromJson(Map<String, dynamic> json) => StorySummary(
    id: json['id'] as String,
    title: json['title'] as String,
    description: json['description'] as String,
    genre: json['genre'] as String,
    mode: (json['mode'] as String?) ?? 'interactive',
    supportsPauseDiverge: (json['supports_pause_diverge'] as bool?) ?? false,
    chaptersCount: (json['chapters_count'] as num?)?.toInt() ?? 0,
    attribution:
        (json['attribution'] as String?) ??
        'Tác phẩm gốc AudioVerse · Giọng tổng hợp kỹ thuật (eSpeak)',
    voiceLabel: (json['voice_label'] as String?) ?? 'synthetic_tts',
  );
}

class StoryChoice {
  const StoryChoice({required this.id, required this.label});
  final String id;
  final String label;
  factory StoryChoice.fromJson(Map<String, dynamic> json) =>
      StoryChoice(id: json['id'] as String, label: json['label'] as String);
}

class SceneInfo {
  const SceneInfo({
    required this.id,
    required this.title,
    required this.text,
    required this.choices,
    required this.memoryNotes,
    required this.ending,
    this.defaultChoiceId,
  });
  final String id;
  final String title;
  final String text;
  final List<StoryChoice> choices;
  final List<String> memoryNotes;
  final bool ending;
  final String? defaultChoiceId;

  factory SceneInfo.fromJson(Map<String, dynamic> json) => SceneInfo(
    id: json['id'] as String,
    title: json['title'] as String,
    text: json['text'] as String,
    choices: (json['choices'] as List<dynamic>)
        .map((v) => StoryChoice.fromJson(v as Map<String, dynamic>))
        .toList(),
    memoryNotes: (json['memory_notes'] as List<dynamic>).cast<String>(),
    ending: json['ending'] as bool,
    defaultChoiceId: json['default_choice_id'] as String?,
  );
}

class StoryRun {
  const StoryRun({
    required this.id,
    required this.storyId,
    required this.version,
    required this.scene,
    this.editionId = 'ben-kia-canh-cua-ed1',
    this.positionMs = 0,
    this.playbackSpeed = 1.0,
    this.parentRunId,
    this.forkedFromVersion,
  });

  final String id;
  final String storyId;
  final String editionId;
  final int version;
  final int positionMs;
  final double playbackSpeed;
  final String? parentRunId;
  final int? forkedFromVersion;
  final SceneInfo scene;

  factory StoryRun.fromJson(Map<String, dynamic> json) => StoryRun(
    id: json['run_id'] as String,
    storyId: json['story_id'] as String,
    editionId: (json['edition_id'] as String?) ?? 'ben-kia-canh-cua-ed1',
    version: json['version'] as int,
    positionMs: (json['position_ms'] as num?)?.toInt() ?? 0,
    playbackSpeed: (json['playback_speed'] as num?)?.toDouble() ?? 1.0,
    parentRunId: json['parent_run_id'] as String?,
    forkedFromVersion: (json['forked_from_version'] as num?)?.toInt(),
    scene: SceneInfo.fromJson(json['scene'] as Map<String, dynamic>),
  );
}

class ContentReportReceipt {
  const ContentReportReceipt({
    required this.reportId,
    required this.workId,
    required this.category,
    required this.status,
  });

  final String reportId;
  final String workId;
  final String category;
  final String status;

  factory ContentReportReceipt.fromJson(Map<String, dynamic> json) =>
      ContentReportReceipt(
        reportId: json['report_id'] as String,
        workId: json['work_id'] as String,
        category: json['category'] as String,
        status: json['status'] as String,
      );
}

class OfflineSceneLease {
  const OfflineSceneLease({
    required this.leaseId,
    required this.sceneId,
    required this.editionId,
    required this.downloadUrl,
    required this.sha256,
    required this.byteSize,
    required this.transcript,
    required this.expiresAt,
    this.revoked = false,
  });

  final String leaseId;
  final String sceneId;
  final String editionId;
  final String downloadUrl;
  final String sha256;
  final int byteSize;
  final String transcript;
  final DateTime expiresAt;
  final bool revoked;

  bool isUsableAt(DateTime now) => !revoked && now.isBefore(expiresAt);

  factory OfflineSceneLease.fromJson(Map<String, dynamic> json) =>
      OfflineSceneLease(
        leaseId: json['lease_id'] as String,
        sceneId: json['scene_id'] as String,
        editionId: (json['edition_id'] as String?) ?? 'ben-kia-canh-cua-ed1',
        downloadUrl: json['download_url'] as String,
        sha256: json['sha256'] as String,
        byteSize: (json['byte_size'] as num).toInt(),
        transcript: (json['transcript'] as String?) ?? '',
        expiresAt: DateTime.parse(json['lease_expires_at'] as String).toUtc(),
      );
}

class TranscriptSegment {
  const TranscriptSegment({
    required this.index,
    required this.text,
    required this.startMs,
    required this.endMs,
    this.speaker = 'narrator',
  });

  final int index;
  final String speaker;
  final String text;
  final int startMs;
  final int endMs;

  factory TranscriptSegment.fromJson(Map<String, dynamic> json) =>
      TranscriptSegment(
        index: (json['index'] as num).toInt(),
        speaker: (json['speaker'] as String?) ?? 'narrator',
        text: json['text'] as String,
        startMs: (json['start_ms'] as num).toInt(),
        endMs: (json['end_ms'] as num).toInt(),
      );
}

class AudiobookChapter {
  const AudiobookChapter({
    required this.id,
    required this.index,
    required this.title,
    required this.summary,
    required this.durationMs,
    required this.audioUrl,
    required this.transcriptSegments,
  });

  final String id;
  final int index;
  final String title;
  final String summary;
  final int durationMs;
  final String audioUrl;
  final List<TranscriptSegment> transcriptSegments;

  factory AudiobookChapter.fromJson(Map<String, dynamic> json) =>
      AudiobookChapter(
        id: json['id'] as String,
        index: (json['index'] as num).toInt(),
        title: json['title'] as String,
        summary: (json['summary'] as String?) ?? '',
        durationMs: (json['duration_ms'] as num).toInt(),
        audioUrl: json['audio_url'] as String,
        transcriptSegments: (json['transcript_segments'] as List<dynamic>)
            .map((e) => TranscriptSegment.fromJson(e as Map<String, dynamic>))
            .toList(),
      );
}

class AudiobookDetail {
  const AudiobookDetail({
    required this.id,
    required this.editionId,
    required this.title,
    required this.author,
    required this.genre,
    required this.description,
    required this.attribution,
    required this.worldSetting,
    required this.suggestedPrompts,
    required this.chapters,
    required this.liveGeminiReady,
    required this.engineLabel,
  });

  final String id;
  final String editionId;
  final String title;
  final String author;
  final String genre;
  final String description;
  final String attribution;
  final String worldSetting;
  final List<String> suggestedPrompts;
  final List<AudiobookChapter> chapters;
  final bool liveGeminiReady;
  final String engineLabel;

  factory AudiobookDetail.fromJson(Map<String, dynamic> json) {
    final wb = (json['world_bible'] as Map<String, dynamic>?) ?? const {};
    final caps = (json['ai_capabilities'] as Map<String, dynamic>?) ?? const {};
    return AudiobookDetail(
      id: json['id'] as String,
      editionId: json['edition_id'] as String,
      title: json['title'] as String,
      author: (json['author'] as String?) ?? '',
      genre: json['genre'] as String,
      description: json['description'] as String,
      attribution: (json['attribution'] as String?) ?? '',
      worldSetting: (wb['setting'] as String?) ?? '',
      suggestedPrompts:
          ((json['suggested_prompts'] as List<dynamic>?) ?? const [])
              .cast<String>(),
      chapters: (json['chapters'] as List<dynamic>)
          .map((e) => AudiobookChapter.fromJson(e as Map<String, dynamic>))
          .toList(),
      liveGeminiReady: (caps['live_gemini_ready'] as bool?) ?? false,
      engineLabel: (caps['engine_label'] as String?) ?? 'Local Contextual AI',
    );
  }
}

class DivergenceBranch {
  const DivergenceBranch({
    required this.divergenceId,
    required this.workId,
    required this.editionId,
    required this.chapterId,
    required this.pauseMs,
    required this.pauseTimestamp,
    required this.userPrompt,
    required this.provider,
    required this.modelVersion,
    required this.sceneTitle,
    required this.whatIfPremise,
    required this.canonAnchor,
    required this.narrationText,
    required this.suggestedFollowups,
    required this.audioUrl,
    required this.durationMs,
    required this.voiceMode,
    this.parentDivergenceId,
    this.heardSegmentsCount = 0,
    this.knownFactsCount = 0,
    this.unheardSegmentsWithheld = 0,
  });

  final String divergenceId;
  final String workId;
  final String editionId;
  final String chapterId;
  final int pauseMs;
  final String pauseTimestamp;
  final String? parentDivergenceId;
  final String userPrompt;
  final String provider;
  final String modelVersion;
  final String sceneTitle;
  final String whatIfPremise;
  final String canonAnchor;
  final String narrationText;
  final List<String> suggestedFollowups;
  final String audioUrl;
  final int durationMs;
  final String voiceMode;
  final int heardSegmentsCount;
  final int knownFactsCount;
  final int unheardSegmentsWithheld;

  factory DivergenceBranch.fromJson(Map<String, dynamic> json) {
    final cs = (json['canon_summary'] as Map<String, dynamic>?) ?? const {};
    return DivergenceBranch(
      divergenceId: json['divergence_id'] as String,
      workId: json['work_id'] as String,
      editionId: (json['edition_id'] as String?) ?? '',
      chapterId: json['chapter_id'] as String,
      pauseMs: (json['pause_ms'] as num?)?.toInt() ?? 0,
      pauseTimestamp: (json['pause_timestamp'] as String?) ?? '00:00',
      parentDivergenceId: json['parent_divergence_id'] as String?,
      userPrompt: json['user_prompt'] as String,
      provider: json['provider'] as String,
      modelVersion: json['model_version'] as String,
      sceneTitle: json['scene_title'] as String,
      whatIfPremise: (json['what_if_premise'] as String?) ?? '',
      canonAnchor: (json['canon_anchor'] as String?) ?? '',
      narrationText: json['narration_text'] as String,
      suggestedFollowups:
          ((json['suggested_followups'] as List<dynamic>?) ?? const [])
              .cast<String>(),
      audioUrl: json['audio_url'] as String,
      durationMs: (json['duration_ms'] as num?)?.toInt() ?? 0,
      voiceMode: (json['voice_mode'] as String?) ?? 'fallback_tone_wav',
      heardSegmentsCount: (cs['heard_segments_count'] as num?)?.toInt() ?? 0,
      knownFactsCount: (cs['known_facts_count'] as num?)?.toInt() ?? 0,
      unheardSegmentsWithheld:
          (cs['unheard_segments_withheld'] as num?)?.toInt() ?? 0,
    );
  }
}
