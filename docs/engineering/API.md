# API contract — demo and production target

## General conventions
Base `/api/v1`; JSON UTF-8; IDs opaque. Mutations require idempotency keys and optimistic version where appropriate. In production: `Authorization: Bearer <access_token>`, authz on every private entity, throttling and request trace ID. **Current demo uses `X-Demo-Actor: demo-local` instead; this header is not authentication and must never be trusted in a real deployment.**

## Implemented demo routes

| Method | Path | Request | Response/status | Notes |
|---|---|---|---|---|
| GET | `/healthz` | none | 200 `{status:ok,environment:demo,ai:disabled,billing:disabled}` | Local only |
| GET | `/api/v1/catalog` | none | 200 work list | Anonymous browse allowed (`ACC-01`); includes `edition_id`, `attribution`, `voice_label` |
| GET | `/api/v1/works/{story_id}` | id | 200/404 | Public metadata + attribution |
| GET | `/api/v1/works/{story_id}/editions` | id | 200 edition list; 404 | Lists fixed & interactive editions with `graph_schema_version` & `ai_derivative_allowed` (`CAT-03`) |
| GET | `/api/v1/works/{story_id}/rights` | id | 200/404 | Public provenance summary (`RightsGrant` state, territories, languages, renewal alert, asset count) |
| POST | `/api/v1/auth/register` | `{email,password,display_name,device_name}` | 201 `{user,session_id,access_token,refresh_token}` | Creates `listener` account & device session (`ACC-02`) |
| POST | `/api/v1/auth/login` | `{email,password,device_name}` | 200 `{user,session_id,access_token,refresh_token}` or 401 | Scrypt verified login (`ACC-02`) |
| POST | `/api/v1/auth/refresh` | `{session_id,refresh_token}` | 200 rotated tokens or 401 | Rotates `access_jti` & `refresh_token`; replay revokes session (`ACC-04`) |
| POST | `/api/v1/auth/logout` | `Bearer <token>` | 200 `{status:revoked}` | Revokes current device session (`ACC-04`) |
| GET | `/api/v1/me/devices` | `Bearer <token>` | 200 session list | Lists user device sessions (`ACC-05`) |
| DELETE | `/api/v1/me/devices/{session_id}` | `Bearer <token>` | 200/404 | Revokes target device session (`ACC-05`) |
| POST | `/api/v1/me/migrate-guest` | `{guest_actor}` + `Bearer <token>` | 200/409 | Idempotent one-time guest-to-account migration (`ACC-03`) |
| GET | `/api/v1/me/export` | `Bearer <token>` | 200 export bundle | Owner-only personal data, sessions, runs & events export (`ACC-07`) |
| DELETE | `/api/v1/me` | `Bearer <token>` | 200 deletion receipt | Revokes sessions, anonymizes runs, deletes PII (`ACC-06`, `SEC-07`) |
| GET | `/api/v1/admin/security-audit` | `Bearer <token>` | 200/403 | Staff RBAC (`legal_reviewer`/`rights_officer`/`compliance_admin`); logs escalation attempts (`ACC-10`, `SEC-12`) |
| POST | `/api/v1/runs` | `{"story_id":"ben-kia-canh-cua"}` | 201 run snapshot; 401/403 | Pins `edition_id` & `state_checksum` (`INT-08`) |
| GET | `/api/v1/runs/{run_id}` | `Bearer` or demo header | 200/401/404 snapshot | Strictly isolated to owner (`SEC-02`) |
| POST | `/api/v1/runs/{run_id}/choices` | body below | 200 snapshot; 409 stale/reuse; 422 invalid; 401/403/404 | Commits chained `event_hash` & snapshot |
| GET | `/api/v1/runs/{run_id}/events` | `Bearer` or demo header | 200 event list | Ordered, includes `event_hash` |
| POST | `/api/v1/runs/{run_id}/restore` | `Bearer` or demo header | 200 restored snapshot; 409 tamper; 404 | Deterministic event replay & hash verification (`INT-18`) |
| POST | `/api/v1/runs/{run_id}/passive-next` | `{expected_version,idempotency_key}` | 200 next scene; 409/422 | Applies passive authored default choice (`INT-09`) |
| POST | `/api/v1/runs/{run_id}/fork` | `{target_version}` | 201 new forked run; 404/422 | Non-destructive versioned rewind / what-if fork (`INT-13`, `INT-17`) |
| POST | `/api/v1/runs/{run_id}/migrate-edition` | `{target_edition_id,scene_mapping}` | 200 migrated run; 404/409 | Explicit compatible edition migration with audit; fails closed on mismatch |
| POST | `/api/v1/studio/validate-graph` | `{story}` | 200 validation report; 422 | Rejects dangling targets, unreachable nodes, dead-end cycles & unsatisfiable choices (`INT-11`) |
| POST | `/api/v1/runs/{run_id}/narrative-draft` | `{idempotency_key,user_intent,provider,territory,allowed_age_rating}` | 201 non-canonical draft + usage; 403/422/429/503 | Gated by `ai_enabled`, `derivative` rights, prompt-injection boundary, budget, schema/world validator & moderation (`NAR-02`–`NAR-12`, `SEC-05`) |
| GET | `/api/v1/runs/{run_id}/narrative-drafts` | `Bearer` or demo header | 200 draft audit list; 404 | Owner-only non-canonical narrative draft & usage log (`NAR-08`) |
| POST | `/api/v1/tts/synthesize` | `{work_id,scene_id,text,idempotency_key,locale,voice_id,speed,cache_scope,preferred_provider,max_cost_usd}` | 201 synthesis job + checksum/transcript/provenance; 403/422/503 | Enforces `tts` right, Vietnamese pronunciation dict, cost routing, failover, idempotency & rights-scoped cache (`TTS-02`–`TTS-12`, `LOC-02`) |
| GET | `/api/v1/tts/prerendered/{scene_id}` | query `territory` | 200 pre-rendered clip provenance; 403/404 | Resolves authorized pre-rendered clip without LLM/TTS (`TTS-08`) |
| GET | `/api/v1/tts/benchmark` | none | 200 candidate benchmark | Reports p50/p95 first-audio latency & unit cost across `>=2` Vietnamese TTS candidates (`TTS-11`) |
| POST | `/api/v1/tts/voice-clone/validate` | `{voice_owner_id,consent_record_sha256,explicit_signed_consent}` | 200 or 403 | Fail-closed consent + `voice_clone` + `training` gate (`TTS-14`, `RGT-07`) |
| POST | `/api/v1/studio/invitations` | `{email,target_role}` + staff `Bearer` | 201 invitation token; 403 | Role invitation workflow (`CMS-01`, `CMS-12`) |
| POST | `/api/v1/studio/invitations/accept` | `{invite_token}` + `Bearer` | 200 role upgrade; 403/404 | Verifies email match & updates role with audit (`CMS-01`) |
| POST | `/api/v1/studio/works` | `{work_id,title,description,genre,locale,mode,age_rating}` + creator `Bearer` | 201 draft work; 403/409 | Creates unpublished draft work (`CMS-02`) |
| POST | `/api/v1/studio/works/{work_id}/editions` | `{story}` + creator `Bearer` | 201 draft edition + graph stats; 403/422 | Validates graph reachability/endings & versions `world_bible` (`CMS-02`–`CMS-04`) |
| POST | `/api/v1/studio/uploads` | `{work_id,edition_id,scene_id,filename,audio_base64,transcript,mime_type}` + creator `Bearer` | 201 quarantined upload; 413/422 | Quota, malware signature, SHA-256 & audio QC in quarantine (`CMS-05`, `CMS-06`) |
| POST | `/api/v1/studio/editions/{edition_id}/submit-review` | `{rights_grant_id,rights_evidence_sha256,source_url}` + creator `Bearer` | 200 `in_review`; 422 | Blocks prohibited scrape URLs; submits evidence (`CMS-07`) |
| POST | `/api/v1/studio/editions/{edition_id}/review-rights` | `{approved,note}` + rights staff `Bearer` | 200; 403 self-approval | Maker-checker rights review (`CMS-07`, `CMS-12`) |
| POST | `/api/v1/studio/editions/{edition_id}/review-moderation` | `{approved,age_rating,note}` + legal/admin `Bearer` | 200; 403/422 | Safety moderation & age classification (`CMS-07`, `SEC-15`) |
| POST | `/api/v1/studio/editions/{edition_id}/publish` | `{scheduled_publish_at}` + staff `Bearer` | 200 published/scheduled; 403 | Requires rights + moderation approvals; hides future schedule (`CMS-08`, `CAT-09`) |
| POST | `/api/v1/studio/works/{work_id}/unpublish` | staff `Bearer` | 200 unpublished; 403 | Immediately hides work & logs immutable audit (`CMS-08`) |
| POST | `/api/v1/studio/works/{work_id}/rollback` | `{target_edition_id,reason}` + staff `Bearer` | 200 active edition rolled back; 403 | Preserves prior immutable `editions` for active runs (`CMS-09`) |
| GET | `/api/v1/studio/published-works` | none | 200 public CMS catalog | Excludes drafts, unpublished & future-scheduled editions (`CAT-09`) |
| GET | `/api/v1/studio/works/{work_id}/dashboard` | owner/staff `Bearer` | 200 stats; 403 cross-creator | Authorized creator performance stats (`CMS-10`) |
| GET | `/api/v1/studio/works/{work_id}/audit` | staff `Bearer` | 200 immutable publish audit; 403 | Append-only DB-protected CMS publish audit (`CMS-12`) |
| POST | `/api/v1/reports` | `{work_id,edition_id,category,reason}` | 201 report ticket | Listener content safety & broken-audio reporting (`SEC-15`) |
| PUT | `/api/v1/me/privacy/analytics` | `{analytics_opt_out}` | 200 preference | Stores user analytics opt-out preference (`LIB-07`) |
| POST | `/api/v1/telemetry/events` | `{event_type,platform,app_version,work_id,edition_id,scene_id,network_class,properties}` | 201 recorded or suppressed; 422 | Honors opt-out, anonymizes actor hash, strips prohibited raw text/PII (`OPS-01`, `OPS-05`) |
| POST | `/api/v1/ops/cost-ledger/debit` | `{idempotency_key,provider,model_version,operation,input_tokens,output_tokens,tts_characters,gpu_seconds,latency_ms,status,user_segment,run_id,actor_cap_usd,global_cap_usd}` | 201 immutable ledger debit; 429 cap; 503 kill/circuit | Atomic idempotent AI cost ledger with budget guardrails (`BIL-07`, `BIL-08`, `OPS-04`) |
| POST | `/api/v1/admin/kill-switches/{switch_key}` | `{enabled,reason}` + staff `Bearer` | 200 toggle; 403 | Immediately halts remote generation without app release (`OPS-07`) |
| POST | `/api/v1/admin/circuit-breakers/{provider}/reset` | staff `Bearer` | 200 closed; 403 | Resets opened provider circuit breaker (`OPS-03`) |
| GET | `/api/v1/admin/ops/dashboard` | staff `Bearer` + query thresholds | 200 dashboard + alerts; 403 | Crash-free rate, contradiction rate, p50/p95 latencies, cost summary, funnel & alerts (`OPS-01`–`OPS-08`) |
| GET | `/api/v1/audiobooks/{work_id}` | id | 200 audiobook chapters, synced transcripts, world_bible & AI capabilities; 404 | Chaptered audiobook detail (`CAT-06`, `PLY-04`, `PLY-12`) |
| GET | `/api/v1/audiobooks/{work_id}/chapters/{chapter_id}/audio` | optional `Range` | 200/206 `audio/wav`; 403/404/416 | Streams verified chapter WAV with byte-range scrubbing (`CAT-06`, `PLY-04`) |
| POST | `/api/v1/audiobooks/{work_id}/diverge` | `{chapter_id,position_ms,user_prompt,idempotency_key,parent_divergence_id,use_live_llm}` | 201 alternate timeline + playable WAV; 403/422/429/503 | Pause-and-Diverge AI using strict anti-spoiler Canon-Up-To-Timestamp, optional live Gemini API, local fallback & playable Vietnamese narration (`INT-10`, `NAR-02`–`NAR-12`) |
| GET | `/api/v1/audiobooks/{work_id}/divergences` | `Bearer` or demo header | 200 saved alternate timelines | Lists actor-scoped divergence branches persisted in SQLite |
| GET | `/api/v1/audiobooks/{work_id}/divergences/{divergence_id}/audio` | optional `Range` | 200/206 `audio/wav`; 403/404/416 | Streams synthesized WAV narration for an AI divergence branch |
| GET | `/studio` | none | 200 HTML | Localhost Content Studio workflow overview |
| POST | `/api/v1/runs/{run_id}/progress` | `{position_ms,playback_speed}` | 200 `{run_id,position_ms,playback_speed,updated_at}`; 401/404/422 | Writes back listening position & speed (`PLY-05`, `PLY-08`) |
| POST | `/api/v1/me/library/{work_id}` | `{"followed":true}` | 200 `{work_id,followed,updated_at}`; 401/404 | Idempotent library follow/unfollow toggle (`LIB-01`) |
| GET | `/api/v1/me/library` | `Bearer` or demo header | 200 `{items:[...]}` | Returns followed library works for actor (`LIB-01`) |
| GET | `/api/v1/me/continue-listening` | `Bearer` or demo header | 200 `{items:[...]}` | Returns active runs ordered by `updated_at` with `position_ms` & `playback_speed` (`LIB-02`, `INT-12`) |
| POST | `/api/v1/playback/authorize` | `{work_id,scene_id,edition_id,action,territory,ttl_seconds}` | 200 signed media grant (`url`,`token`,`expires_at`,`sha256`); 401/403/404 | Checks rights, asset quarantine & `user_entitlements` (`PLY-10`, `PLY-15`, `SEC-09`) |
| POST | `/api/v1/downloads/leases` | `{work_id,scene_id,edition_id,territory,lease_seconds,max_bytes}` | 200 offline lease + transcript/attribution (`PLY-10`, `PLY-11`, `PLY-18`); 401/403/404 | Enforces `offline` rights, entitlement & storage quota (`OFFLINE_STORAGE_QUOTA_EXCEEDED`) |
| GET | `/api/v1/downloads/leases/{lease_id}/validate` | `Bearer` or demo header | 200 validated lease; 401/403/404 | Rejects expired/revoked lease, revoked entitlement, `cache_epoch` mismatch or revoked `offline` rights (`PLY-10`) |
| GET | `/api/v1/media/{asset_id}?token=...` | signed token + optional `Range` | 200 full or 206 byte-range; 401/403/416 | Revalidates token TTL, actor, session, entitlement, `cache_epoch` & rights at delivery |
| POST | `/api/v1/admin/media/{asset_id}/invalidate` | `Bearer <token>` (staff role) | 200 `{asset_id,cache_epoch,status}` or 403 | Bumps `cache_epoch`, immediately invalidating outstanding signed URLs |
| GET | `/api/v1/audio/{scene_id}.mp3` | scene | 200 audio; 403 if public sample disabled/quarantined; 404 | Local sample route (disabled when `allow_public_sample_audio=False`) |
| GET | `/` | none | 200 HTML | Browser demo |

### POST choice example
```json
{
  "choice_id": "follow-tracks",
  "expected_version": 0,
  "idempotency_key": "f77fda344c434ccb90d1d4b69de8a717"
}
```

### Run snapshot response shape
```json
{
  "run_id": "opaque-uuid",
  "story_id": "ben-kia-canh-cua",
  "version": 1,
  "flags": {"saw_tracks": true},
  "scene": {
    "id": "s1", "title": "Trong kho thiết bị",
    "text": "...", "memory_notes": [],
    "choices": [{"id": "take-key", "label": "Giữ chìa khóa B"}],
    "ending": false
  }
}
```

Choice replay with same key/choice returns the original snapshot even if later transitions have happened; reused key with different choice returns 409. Concurrent stale versions return 409 and require client refresh. Preconditions are evaluated by server, not by hiding buttons alone.

## Planned authenticated production endpoints (NOT implemented)

| Domain | Suggested paths | Security requirement |
|---|---|---|
| Identity | `/auth/*`, `/me`, `/me/devices` | OAuth/OIDC, rotation, revocation |
| Catalog | `/works`, `/works/{id}/editions`, `/episodes` | Visibility, territory, age + publish window |
| Playback | `/playback/authorize`, `/progress`, `/downloads` | Signed scoped URL, entitlement, rate limit |
| Interactive | `/runs`, `/runs/{id}/choices`, `/runs/{id}/render`, `/runs/{id}/events` | Optimistic version, cost cap, owner auth |
| AI jobs | `/generations/{job_id}` | Job owner, version, rights and billing |
| Billing | `/billing/offerings`, `/billing/restore`, `/billing/events` | Store signature verification, replay prevention |
| Creator | `/creator/works`, `/creator/assets` | Creator RBAC and antivirus scan |
| Rights | `/admin/rights/{id}/review`, `/admin/takedowns` | Dual-control workflow and append-only audit |
| Observability | `/admin/cost-ledger`, `/admin/incidents` | Staff-only with least privilege |

## Error model for production
Use `{error:{code,message,request_id,retryable}}` (planned), not stack traces. Important codes: `RIGHTS_NOT_GRANTED`, `LICENSE_EXPIRED`, `CONTENT_NOT_AVAILABLE`, `PAYMENT_REQUIRED`, `QUOTA_EXCEEDED`, `STORY_VERSION_CONFLICT`, `GENERATION_PENDING`, `PROVIDER_TIMEOUT`, `MODERATION_BLOCK`, `UNAUTHORIZED`. Current demo uses FastAPI default `detail` errors.

## Server/client compatibility rules
Version all story editions, API schemas and asset manifests independently. Changing scene graph IDs requires migration; old runs must refer to preserved edition. Mobile must never compute entitlements or blindly trust generated text. Public API OpenAPI contract tests should be added T003-T004.
