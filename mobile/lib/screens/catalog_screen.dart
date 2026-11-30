import 'dart:async';
// ignore: deprecated_member_use
import 'package:flutter/material.dart';
import '../models/story_models.dart';
import '../services/api_client.dart';
import '../services/scene_audio_controller.dart';
import 'audiobook_screen.dart';
import 'story_screen.dart';

class CatalogScreen extends StatefulWidget {
  const CatalogScreen({super.key, this.api, this.audioControllerBuilder});

  final AudioVerseApi? api;
  final SceneAudioController Function()? audioControllerBuilder;

  @override
  State<CatalogScreen> createState() => _CatalogScreenState();
}

class _CatalogScreenState extends State<CatalogScreen> {
  late final AudioVerseApi _api;
  late final bool _ownsApi;
  late Future<List<StorySummary>> _works;
  Set<String> _followedIds = <String>{};
  bool _analyticsOptOut = false;
  String? _privacyMessage;

  @override
  void initState() {
    super.initState();
    _ownsApi = widget.api == null;
    _api = widget.api ?? AudioVerseApi();
    _works = _api.catalog();
    unawaited(_loadLibraryAndTelemetry());
  }

  Future<void> _loadLibraryAndTelemetry() async {
    try {
      final ids = await _api.followedWorkIds();
      if (mounted) {
        setState(() {
          _followedIds = ids;
        });
      }
    } catch (_) {
      // Non-fatal if library endpoint is unreachable on initial offline boot.
    }
    try {
      await _api.recordTelemetryEvent('app_open');
    } catch (_) {}
  }

  Future<void> _toggleFollow(String workId) async {
    final nextState = !_followedIds.contains(workId);
    try {
      final confirmed = await _api.setWorkFollow(workId, followed: nextState);
      if (mounted) {
        setState(() {
          final updated = Set<String>.from(_followedIds);
          if (confirmed) {
            updated.add(workId);
          } else {
            updated.remove(workId);
          }
          _followedIds = updated;
        });
      }
    } catch (e) {
      if (mounted) {
        ScaffoldMessenger.of(
          context,
        ).showSnackBar(SnackBar(content: Text('Không cập nhật được thư viện: $e')));
      }
    }
  }

  Future<void> _openPrivacyDialog() async {
    await showDialog<void>(
      context: context,
      builder: (ctx) => StatefulBuilder(
        builder: (ctx, setDialogState) => AlertDialog(
          title: const Text('Quyền riêng tư & Phân tích'),
          content: Column(
            mainAxisSize: MainAxisSize.min,
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              const Text(
                'AudioVerse không ghi lại văn bản truyện hoặc giọng nói của bạn trong telemetry.',
              ),
              const SizedBox(height: 12),
              SwitchListTile(
                contentPadding: EdgeInsets.zero,
                title: const Text('Từ chối thu thập phân tích'),
                subtitle: const Text('Tắt hoàn toàn việc gửi sự kiện sử dụng'),
                value: _analyticsOptOut,
                onChanged: (val) async {
                  try {
                    final saved = await _api.setAnalyticsOptOut(val);
                    if (mounted) {
                      setState(() {
                        _analyticsOptOut = saved;
                        _privacyMessage = saved
                            ? 'Đã tắt thu thập dữ liệu phân tích.'
                            : 'Đã bật phân tích ẩn danh.';
                      });
                    }
                    setDialogState(() {});
                  } catch (e) {
                    if (mounted) {
                      setState(() {
                        _privacyMessage = 'Lỗi lưu cài đặt quyền riêng tư: $e';
                      });
                    }
                    setDialogState(() {});
                  }
                },
              ),
              if (_privacyMessage != null)
                Padding(
                  padding: const EdgeInsets.only(top: 8),
                  child: Text(
                    _privacyMessage!,
                    style: const TextStyle(color: Color(0xFF67D8C4)),
                  ),
                ),
            ],
          ),
          actions: [
            TextButton(
              onPressed: () => Navigator.of(ctx).pop(),
              child: const Text('Đóng'),
            ),
          ],
        ),
      ),
    );
  }

  @override
  void dispose() {
    if (_ownsApi) {
      _api.dispose();
    }
    super.dispose();
  }

  @override
  Widget build(BuildContext context) => Scaffold(
    appBar: AppBar(
      title: const Text('◉ AudioVerse'),
      backgroundColor: Colors.transparent,
      actions: [
        IconButton(
          tooltip: 'Quyền riêng tư',
          icon: Icon(
            _analyticsOptOut ? Icons.privacy_tip : Icons.privacy_tip_outlined,
          ),
          onPressed: _openPrivacyDialog,
        ),
      ],
    ),
    body: SafeArea(
      child: Padding(
        padding: const EdgeInsets.all(20),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Text(
              'TRUYỆN AUDIO TƯƠNG TÁC',
              style: TextStyle(
                color: Theme.of(context).colorScheme.primary,
                letterSpacing: 2,
              ),
            ),
            const SizedBox(height: 8),
            const Text(
              'Một câu chuyện.\nNhiều số phận.',
              style: TextStyle(fontSize: 33, fontWeight: FontWeight.w800),
            ),
            const SizedBox(height: 14),
            const Text(
              'Bản demo chạy với backend cục bộ. Chỉ sử dụng nội dung nguyên bản.',
              style: TextStyle(color: Colors.white70),
            ),
            const SizedBox(height: 28),
            Expanded(
              child: FutureBuilder<List<StorySummary>>(
                future: _works,
                builder: (context, snapshot) {
                  if (snapshot.hasError) {
                    return Center(
                      child: Column(
                        mainAxisSize: MainAxisSize.min,
                        children: [
                          const Text('Không kết nối được backend local.'),
                          const SizedBox(height: 8),
                          Text(
                            '${snapshot.error}',
                            textAlign: TextAlign.center,
                          ),
                          TextButton(
                            onPressed: () {
                              setState(() {
                                _works = _api.catalog();
                              });
                              unawaited(_loadLibraryAndTelemetry());
                            },
                            child: const Text('Thử lại'),
                          ),
                        ],
                      ),
                    );
                  }
                  if (!snapshot.hasData) {
                    return const Center(child: CircularProgressIndicator());
                  }
                  return ListView.builder(
                    itemCount: snapshot.data!.length,
                    itemBuilder: (context, index) {
                      final story = snapshot.data![index];
                      final isFollowed = _followedIds.contains(story.id);
                      final voiceBadge = story.voiceLabel == 'synthetic_tts'
                          ? 'Giọng đọc AI (tổng hợp)'
                          : 'Giọng người kể bản quyền';
                      final cardEyebrow = story.isAudiobook
                          ? 'AUDIOBOOK · AI ĐỔI KỊCH BẢN (${story.chaptersCount} CHƯƠNG)'
                          : 'AUDIOVERSE ORIGINAL';
                      return Card(
                        child: Padding(
                          padding: const EdgeInsets.all(16),
                          child: Column(
                            crossAxisAlignment: CrossAxisAlignment.start,
                            children: [
                              Text(
                                cardEyebrow,
                                style: const TextStyle(
                                  fontSize: 11,
                                  letterSpacing: 2,
                                ),
                              ),
                              const SizedBox(height: 12),
                              Text(
                                story.title,
                                style: const TextStyle(
                                  fontSize: 24,
                                  fontWeight: FontWeight.bold,
                                ),
                              ),
                              const SizedBox(height: 8),
                              Text(story.description),
                              const SizedBox(height: 10),
                              Text(
                                '${story.genre} · $voiceBadge',
                                style: const TextStyle(
                                  color: Colors.white70,
                                  fontSize: 12,
                                ),
                              ),
                              const SizedBox(height: 4),
                              Text(
                                story.attribution,
                                style: const TextStyle(
                                  color: Colors.white54,
                                  fontSize: 11,
                                ),
                              ),
                              const SizedBox(height: 12),
                              Wrap(
                                spacing: 8,
                                runSpacing: 8,
                                children: [
                                  FilledButton.icon(
                                    icon: Icon(
                                      story.isAudiobook
                                          ? Icons.auto_awesome
                                          : Icons.headphones,
                                    ),
                                    label: Text(
                                      story.isAudiobook
                                          ? 'Nghe Audiobook & AI Đổi kịch bản'
                                          : 'Bắt đầu trải nghiệm',
                                    ),
                                    onPressed: () => Navigator.push(
                                      context,
                                      MaterialPageRoute(
                                        builder: (_) => story.isAudiobook
                                            ? AudiobookScreen(
                                                story: story,
                                                api: widget.api,
                                                audioController: widget
                                                    .audioControllerBuilder
                                                    ?.call(),
                                              )
                                            : StoryScreen(
                                                story: story,
                                                api: widget.api,
                                                audioController: widget
                                                    .audioControllerBuilder
                                                    ?.call(),
                                              ),
                                      ),
                                    ),
                                  ),
                                  OutlinedButton.icon(
                                    icon: Icon(
                                      isFollowed
                                          ? Icons.bookmark
                                          : Icons.bookmark_border,
                                    ),
                                    label: Text(
                                      isFollowed ? 'Đang theo dõi' : 'Theo dõi',
                                    ),
                                    onPressed: () => _toggleFollow(story.id),
                                  ),
                                ],
                              ),
                            ],
                          ),
                        ),
                      );
                    },
                  );
                },
              ),
            ),
          ],
        ),
      ),
    ),
  );
}
