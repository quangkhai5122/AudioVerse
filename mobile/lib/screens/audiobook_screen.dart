import 'dart:async';
// ignore: deprecated_member_use
import 'package:flutter/material.dart';
import '../models/story_models.dart';
import '../services/api_client.dart';
import '../services/scene_audio_controller.dart';

class AudiobookScreen extends StatefulWidget {
  const AudiobookScreen({
    super.key,
    required this.story,
    this.api,
    this.audioController,
  });

  final StorySummary story;
  final AudioVerseApi? api;
  final SceneAudioController? audioController;

  @override
  State<AudiobookScreen> createState() => _AudiobookScreenState();
}

class _AudiobookScreenState extends State<AudiobookScreen> {
  static const List<double> _speedOptions = <double>[0.8, 1.0, 1.25, 1.5, 2.0];

  late final AudioVerseApi _api;
  late final bool _ownsApi;
  late final SceneAudioController _audio;
  final TextEditingController _promptController = TextEditingController();

  AudiobookDetail? _detail;
  List<DivergenceBranch> _branches = <DivergenceBranch>[];
  DivergenceBranch? _activeBranch;
  DivergenceBranch? _parentDivergence;

  StreamSubscription<bool>? _playingSub;
  StreamSubscription<Duration>? _positionSub;

  int _chapterIndex = 0;
  int _positionMs = 0;
  double _speed = 1.0;
  bool _playing = false;
  bool _autoNext = true;
  bool _loading = true;
  bool _diverging = false;
  String? _error;
  String? _statusNote;

  @override
  void initState() {
    super.initState();
    _ownsApi = widget.api == null;
    _api = widget.api ?? AudioVerseApi();
    _audio = widget.audioController ?? JustAudioSceneController();
    _playingSub = _audio.playingStream.listen((value) {
      if (mounted) {
        setState(() => _playing = value);
      }
    });
    _positionSub = _audio.positionStream.listen((pos) {
      if (!mounted) return;
      final ms = pos.inMilliseconds;
      if (_activeBranch == null) {
        setState(() => _positionMs = ms);
        final ch = _currentChapter;
        if (_autoNext &&
            ch != null &&
            ch.durationMs > 0 &&
            ms >= ch.durationMs - 250 &&
            _chapterIndex + 1 < (_detail?.chapters.length ?? 0) &&
            _playing) {
          unawaited(_selectChapter(_chapterIndex + 1, autoPlay: true));
        }
      }
    });
    unawaited(_loadAudiobook());
  }

  AudiobookChapter? get _currentChapter {
    final chapters = _detail?.chapters;
    if (chapters == null || chapters.isEmpty) return null;
    return chapters[_chapterIndex.clamp(0, chapters.length - 1)];
  }

  String _formatMs(int ms) {
    final secs = (ms < 0 ? 0 : ms) ~/ 1000;
    final m = (secs ~/ 60).toString().padLeft(2, '0');
    final s = (secs % 60).toString().padLeft(2, '0');
    return '$m:$s';
  }

  Future<void> _loadAudiobook() async {
    setState(() {
      _loading = true;
      _error = null;
    });
    try {
      final detail = await _api.getAudiobook(widget.story.id);
      List<DivergenceBranch> saved = <DivergenceBranch>[];
      try {
        saved = await _api.listDivergences(widget.story.id);
      } catch (_) {}
      if (!mounted) return;
      setState(() {
        _detail = detail;
        _branches = saved;
        _loading = false;
      });
      await _selectChapter(0, autoPlay: false);
    } catch (e) {
      if (!mounted) return;
      setState(() {
        _error = 'Không tải được audiobook: $e';
        _loading = false;
      });
    }
  }

  Future<void> _selectChapter(int index, {bool autoPlay = false}) async {
    final detail = _detail;
    if (detail == null || index < 0 || index >= detail.chapters.length) return;
    final ch = detail.chapters[index];
    setState(() {
      _chapterIndex = index;
      _positionMs = 0;
      _activeBranch = null;
      _parentDivergence = null;
      _statusNote = 'Đang ở ${ch.title}. Bạn có thể bấm nghe hoặc dừng để đổi kịch bản.';
    });
    try {
      await _audio.stop();
      await _audio.setUrl(_api.resolveMediaUrl(ch.audioUrl));
      await _audio.setSpeed(_speed);
      if (autoPlay) {
        await _audio.play();
      }
    } catch (e) {
      if (mounted) {
        setState(() {
          _statusNote = 'Chưa tải được audio chương (${ch.id}): $e';
        });
      }
    }
  }

  Future<void> _jumpToSegment(TranscriptSegment seg) async {
    final target = Duration(milliseconds: seg.startMs);
    setState(() {
      _activeBranch = null;
      _positionMs = seg.startMs;
      _statusNote = 'Đã chuyển tới mốc ${_formatMs(seg.startMs)}. Sẵn sàng nghe hoặc rẽ nhánh tại đây.';
    });
    try {
      await _audio.seek(target);
    } catch (_) {}
  }

  Future<void> _setSpeed(double nextSpeed) async {
    setState(() => _speed = nextSpeed);
    try {
      await _audio.setSpeed(nextSpeed);
    } catch (_) {}
  }

  Future<void> _submitDivergence() async {
    final ch = _currentChapter;
    if (ch == null || _diverging) return;
    final prompt = _promptController.text.trim();
    if (prompt.length < 3) {
      setState(() {
        _statusNote = 'Hãy nhập giả thuyết rẽ nhánh (tối thiểu 3 ký tự).';
      });
      return;
    }

    setState(() {
      _diverging = true;
      _statusNote = 'AI đang đọc tri thức đến mốc ${_formatMs(_positionMs)} và tạo nhánh mới...';
    });

    try {
      await _audio.pause();
      final key =
          'div_${DateTime.now().microsecondsSinceEpoch}_${ch.id}_$_positionMs';
      final branch = await _api.divergeAudiobook(
        workId: widget.story.id,
        chapterId: ch.id,
        positionMs: _positionMs,
        userPrompt: prompt,
        idempotencyKey: key,
        parentDivergenceId: _parentDivergence?.divergenceId,
      );
      if (!mounted) return;
      setState(() {
        _activeBranch = branch;
        _parentDivergence = null;
        _branches = <DivergenceBranch>[
          branch,
          ..._branches.where((b) => b.divergenceId != branch.divergenceId),
        ];
        _diverging = false;
        _statusNote =
            'Đã tạo nhánh song song "${branch.sceneTitle}" (${branch.provider}). Bản gốc vẫn giữ nguyên.';
      });
      try {
        await _audio.stop();
        await _audio.setUrl(_api.resolveMediaUrl(branch.audioUrl));
        await _audio.setSpeed(_speed);
      } catch (_) {}
    } catch (e) {
      if (!mounted) return;
      setState(() {
        _diverging = false;
        _statusNote = 'Không tạo được nhánh AI: $e';
      });
    }
  }

  Future<void> _openSavedBranch(DivergenceBranch branch) async {
    setState(() {
      _activeBranch = branch;
      _parentDivergence = null;
      _statusNote = 'Đang xem nhánh song song "${branch.sceneTitle}".';
    });
    try {
      await _audio.stop();
      await _audio.setUrl(_api.resolveMediaUrl(branch.audioUrl));
      await _audio.setSpeed(_speed);
    } catch (_) {}
  }

  Future<void> _returnToCanon() async {
    final ch = _currentChapter;
    if (ch == null) return;
    final resumeMs = _positionMs;
    setState(() {
      _activeBranch = null;
      _parentDivergence = null;
      _statusNote = 'Đã quay lại bản gốc ${ch.title} tại mốc ${_formatMs(resumeMs)}.';
    });
    try {
      await _audio.stop();
      await _audio.setUrl(_api.resolveMediaUrl(ch.audioUrl));
      await _audio.setSpeed(_speed);
      if (resumeMs > 0) {
        await _audio.seek(Duration(milliseconds: resumeMs));
      }
    } catch (_) {}
  }

  @override
  void dispose() {
    _playingSub?.cancel();
    _positionSub?.cancel();
    _promptController.dispose();
    _audio.dispose();
    if (_ownsApi) {
      _api.dispose();
    }
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    final detail = _detail;
    final ch = _currentChapter;
    final branch = _activeBranch;

    return Scaffold(
      appBar: AppBar(
        title: Text(widget.story.title),
        backgroundColor: Colors.transparent,
      ),
      body: SafeArea(
        child: _loading
            ? const Center(child: CircularProgressIndicator())
            : _error != null
            ? Center(
                child: Padding(
                  padding: const EdgeInsets.all(20),
                  child: Column(
                    mainAxisSize: MainAxisSize.min,
                    children: [
                      Text(_error!, textAlign: TextAlign.center),
                      const SizedBox(height: 12),
                      FilledButton(
                        onPressed: _loadAudiobook,
                        child: const Text('Thử lại'),
                      ),
                    ],
                  ),
                ),
              )
            : ListView(
                padding: const EdgeInsets.all(18),
                children: [
                  Text(
                    'AUDIOBOOK CÓ GIỌNG ĐỌC · AI ĐỔI KỊCH BẢN',
                    style: TextStyle(
                      color: Theme.of(context).colorScheme.primary,
                      letterSpacing: 1.8,
                      fontSize: 11,
                      fontWeight: FontWeight.w700,
                    ),
                  ),
                  const SizedBox(height: 6),
                  Text(
                    detail!.title,
                    style: const TextStyle(
                      fontSize: 22,
                      fontWeight: FontWeight.bold,
                    ),
                  ),
                  const SizedBox(height: 4),
                  Text(
                    detail.attribution,
                    style: const TextStyle(color: Colors.white60, fontSize: 12),
                  ),
                  const SizedBox(height: 12),

                  // Chapter selector + Auto-next toggle (`CAT-06`, `PLY-04`)
                  Wrap(
                    spacing: 8,
                    runSpacing: 8,
                    children: [
                      for (var i = 0; i < detail.chapters.length; i++)
                        ChoiceChip(
                          label: Text(
                            'Ch.${detail.chapters[i].index} (${_formatMs(detail.chapters[i].durationMs)})',
                          ),
                          selected: i == _chapterIndex,
                          onSelected: (_) => _selectChapter(i),
                        ),
                    ],
                  ),
                  SwitchListTile(
                    contentPadding: EdgeInsets.zero,
                    dense: true,
                    title: const Text('Tự động chuyển sang chương tiếp theo'),
                    value: _autoNext,
                    onChanged: (v) => setState(() => _autoNext = v),
                  ),

                  // Player Card
                  Card(
                    child: Padding(
                      padding: const EdgeInsets.all(14),
                      child: Column(
                        crossAxisAlignment: CrossAxisAlignment.start,
                        children: [
                          Text(
                            branch != null
                                ? 'Đang phát nhánh AI: ${branch.sceneTitle}'
                                : ch!.title,
                            style: const TextStyle(
                              fontWeight: FontWeight.bold,
                              fontSize: 16,
                            ),
                          ),
                          const SizedBox(height: 6),
                          Row(
                            children: [
                              IconButton(
                                tooltip: 'Lùi 10 giây',
                                icon: const Icon(Icons.replay_10),
                                onPressed: () => _audio.seekRelative(
                                  const Duration(seconds: -10),
                                ),
                              ),
                              FilledButton.icon(
                                icon: Icon(
                                  _playing ? Icons.pause : Icons.play_arrow,
                                ),
                                label: Text(_playing ? 'Tạm dừng' : 'Nghe'),
                                onPressed: () async {
                                  if (_playing) {
                                    await _audio.pause();
                                  } else {
                                    await _audio.play();
                                  }
                                },
                              ),
                              IconButton(
                                tooltip: 'Tiến 10 giây',
                                icon: const Icon(Icons.forward_10),
                                onPressed: () => _audio.seekRelative(
                                  const Duration(seconds: 10),
                                ),
                              ),
                              const Spacer(),
                              Text(
                                branch != null
                                    ? _formatMs(branch.durationMs)
                                    : '${_formatMs(_positionMs)} / ${_formatMs(ch!.durationMs)}',
                                style: const TextStyle(
                                  color: Color(0xFFE5BC7B),
                                  fontWeight: FontWeight.w600,
                                ),
                              ),
                            ],
                          ),
                          const SizedBox(height: 8),
                          Wrap(
                            spacing: 6,
                            children: _speedOptions
                                .map(
                                  (s) => ChoiceChip(
                                    label: Text('${s}x'),
                                    selected: (_speed - s).abs() < 0.01,
                                    onSelected: (_) => _setSpeed(s),
                                  ),
                                )
                                .toList(),
                          ),
                        ],
                      ),
                    ),
                  ),

                  if (_statusNote != null)
                    Padding(
                      padding: const EdgeInsets.symmetric(vertical: 8),
                      child: Text(
                        _statusNote!,
                        style: const TextStyle(
                          color: Color(0xFFE5BC7B),
                          fontSize: 12,
                        ),
                      ),
                    ),

                  // Active Alternate Timeline Branch OR Synced Canon Transcript
                  if (branch != null) ...[
                    Card(
                      color: const Color(0xFF231E18),
                      shape: RoundedRectangleBorder(
                        borderRadius: BorderRadius.circular(12),
                        side: const BorderSide(color: Color(0xFFE5BC7B)),
                      ),
                      child: Padding(
                        padding: const EdgeInsets.all(14),
                        child: Column(
                          crossAxisAlignment: CrossAxisAlignment.start,
                          children: [
                            Text(
                              'DÒNG THỜI GIAN SONG SONG · ${branch.provider}',
                              style: const TextStyle(
                                color: Color(0xFF67D8C4),
                                fontSize: 11,
                                fontWeight: FontWeight.w700,
                              ),
                            ),
                            const SizedBox(height: 6),
                            Text(
                              branch.sceneTitle,
                              style: const TextStyle(
                                fontSize: 19,
                                fontWeight: FontWeight.bold,
                                color: Color(0xFFE5BC7B),
                              ),
                            ),
                            const SizedBox(height: 6),
                            Text(
                              'Chống spoiler: đã nạp ${branch.heardSegmentsCount} đoạn đã nghe · ẩn ${branch.unheardSegmentsWithheld} đoạn tương lai.',
                              style: const TextStyle(
                                color: Color(0xFF67D8C4),
                                fontSize: 12,
                              ),
                            ),
                            const SizedBox(height: 10),
                            Text(
                              branch.narrationText,
                              style: const TextStyle(height: 1.65),
                            ),
                            const SizedBox(height: 12),
                            if (branch.suggestedFollowups.isNotEmpty) ...[
                              const Text(
                                'Rẽ nhánh tiếp từ cảnh này:',
                                style: TextStyle(
                                  fontSize: 12,
                                  fontWeight: FontWeight.w600,
                                ),
                              ),
                              const SizedBox(height: 6),
                              Wrap(
                                spacing: 6,
                                runSpacing: 6,
                                children: branch.suggestedFollowups
                                    .map(
                                      (f) => ActionChip(
                                        label: Text(
                                          f,
                                          maxLines: 2,
                                          overflow: TextOverflow.ellipsis,
                                        ),
                                        onPressed: () {
                                          setState(() {
                                            _parentDivergence = branch;
                                            _promptController.text = f;
                                          });
                                        },
                                      ),
                                    )
                                    .toList(),
                              ),
                              const SizedBox(height: 10),
                            ],
                            OutlinedButton.icon(
                              icon: const Icon(Icons.undo),
                              label: const Text('Quay lại Audiobook gốc'),
                              onPressed: _returnToCanon,
                            ),
                          ],
                        ),
                      ),
                    ),
                  ] else if (ch != null) ...[
                    const SizedBox(height: 6),
                    const Text(
                      'Lời kể đồng bộ (nhấn câu bất kỳ để nhảy mốc):',
                      style: TextStyle(
                        fontWeight: FontWeight.w700,
                        fontSize: 13,
                      ),
                    ),
                    const SizedBox(height: 6),
                    for (var i = 0; i < ch.transcriptSegments.length; i++)
                      Builder(
                        builder: (context) {
                          final seg = ch.transcriptSegments[i];
                          final isActive =
                              _positionMs >= seg.startMs &&
                              (_positionMs < seg.endMs ||
                                  i == ch.transcriptSegments.length - 1);
                          return Card(
                            color: isActive
                                ? const Color(0xFF173541)
                                : const Color(0xFF141D2F),
                            child: InkWell(
                              onTap: () => _jumpToSegment(seg),
                              child: Padding(
                                padding: const EdgeInsets.all(10),
                                child: Row(
                                  crossAxisAlignment: CrossAxisAlignment.start,
                                  children: [
                                    Text(
                                      _formatMs(seg.startMs),
                                      style: const TextStyle(
                                        color: Color(0xFFE5BC7B),
                                        fontWeight: FontWeight.w700,
                                        fontSize: 12,
                                      ),
                                    ),
                                    const SizedBox(width: 10),
                                    Expanded(
                                      child: Text(
                                        seg.text,
                                        style: TextStyle(
                                          height: 1.5,
                                          fontWeight: isActive
                                              ? FontWeight.w600
                                              : FontWeight.normal,
                                        ),
                                      ),
                                    ),
                                  ],
                                ),
                              ),
                            ),
                          );
                        },
                      ),
                  ],

                  // Pause & Diverge AI Form (`INT-10`)
                  const SizedBox(height: 14),
                  Card(
                    color: const Color(0xFF122334),
                    child: Padding(
                      padding: const EdgeInsets.all(14),
                      child: Column(
                        crossAxisAlignment: CrossAxisAlignment.start,
                        children: [
                          Text(
                            'DỪNG & ĐỔI KỊCH BẢN (AI WHAT-IF)',
                            style: TextStyle(
                              color: Theme.of(context).colorScheme.primary,
                              fontSize: 11,
                              fontWeight: FontWeight.w800,
                              letterSpacing: 1.5,
                            ),
                          ),
                          const SizedBox(height: 4),
                          Text(
                            'Engine: ${detail.engineLabel}',
                            style: const TextStyle(
                              color: Colors.white70,
                              fontSize: 12,
                            ),
                          ),
                          const SizedBox(height: 8),
                          Wrap(
                            spacing: 6,
                            runSpacing: 6,
                            children: detail.suggestedPrompts
                                .map(
                                  (p) => ActionChip(
                                    label: Text(
                                      p,
                                      maxLines: 1,
                                      overflow: TextOverflow.ellipsis,
                                    ),
                                    onPressed: () {
                                      setState(() {
                                        _parentDivergence = null;
                                        _promptController.text = p;
                                      });
                                    },
                                  ),
                                )
                                .toList(),
                          ),
                          const SizedBox(height: 8),
                          TextField(
                            controller: _promptController,
                            maxLines: 2,
                            decoration: const InputDecoration(
                              border: OutlineInputBorder(),
                              hintText:
                                  "Ví dụ: D'Artagnan không về kịp đêm vũ hội...",
                            ),
                          ),
                          const SizedBox(height: 10),
                          FilledButton.icon(
                            icon: _diverging
                                ? const SizedBox(
                                    width: 16,
                                    height: 16,
                                    child: CircularProgressIndicator(
                                      strokeWidth: 2,
                                    ),
                                  )
                                : const Icon(Icons.auto_awesome),
                            label: Text(
                              _diverging
                                  ? 'AI đang viết nhánh mới...'
                                  : 'Tạo nhánh AI & Đọc tiếp',
                            ),
                            onPressed: _diverging ? null : _submitDivergence,
                          ),
                        ],
                      ),
                    ),
                  ),

                  if (_branches.isNotEmpty) ...[
                    const SizedBox(height: 14),
                    const Text(
                      'Các nhánh song song đã lưu:',
                      style: TextStyle(fontWeight: FontWeight.w700),
                    ),
                    const SizedBox(height: 6),
                    for (final b in _branches)
                      Card(
                        child: ListTile(
                          title: Text(b.sceneTitle),
                          subtitle: Text(
                            '${b.chapterId.toUpperCase()} · ${b.pauseTimestamp} · ${b.userPrompt}',
                            maxLines: 2,
                            overflow: TextOverflow.ellipsis,
                          ),
                          trailing: const Icon(Icons.chevron_right),
                          onTap: () => _openSavedBranch(b),
                        ),
                      ),
                  ],
                ],
              ),
      ),
    );
  }
}
