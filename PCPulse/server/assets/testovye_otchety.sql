-- Импорт: psql -v ON_ERROR_STOP=1 -v installation_id=ИДЕНТИФИКАТОР -f testovye_otchety.sql
-- Идентификатор берётся из рабочего config.ini. Повторный запуск пропускает существующие отчёты.
WITH scenarios(code, played_at, title, seconds, fps, cpu, gpu, temp, ram, installed_ram,
               installed_cpu, board, psu, requirements) AS (
    VALUES
    ('normal', '2026-10-12 19:10+03', 'Counter-Strike 2', 300, 180, 39, 81, 64, 46, 32, 'AMD Ryzen 7 9800X3D', 'ASRock B650M Pro RS WiFi', '750 Вт', ''),
    ('gpu-load', '2026-10-18 20:25+03', 'Cyberpunk 2077', 300, 42, 44, 98, 70, 56, 32, 'AMD Ryzen 7 9800X3D', 'ASRock B650M Pro RS WiFi', '750 Вт', ''),
    ('gpu-hot', '2026-10-27 21:15+03', 'Hogwarts Legacy', 300, 44, 42, 98, 89, 61, 32, 'AMD Ryzen 7 9800X3D', 'ASRock B650M Pro RS WiFi', '750 Вт', ''),
    ('cpu-load', '2026-11-02 18:55+03', 'Cities: Skylines II', 300, 41, 98, 62, 69, 64, 32, 'AMD Ryzen 7 9800X3D', 'ASRock B650M Pro RS WiFi', '750 Вт', ''),
    ('cpu-upgrade', '2026-11-07 19:50+03', 'Microsoft Flight Simulator', 300, 43, 98, 65, 66, 53, 32, 'AMD Ryzen 5 7600X3D', 'ASRock B650M Pro RS WiFi', '750 Вт', 'Processor: AMD Ryzen 7 7800X3D'),
    ('ram-busy', '2026-11-12 19:03+03', 'Dota 2', 60, 110, 53, 76, 62, 94, 16, 'AMD Ryzen 7 9800X3D', 'ASRock B650M Pro RS WiFi', '750 Вт', ''),
    ('ram-upgrade', '2026-11-17 19:20+03', 'S.T.A.L.K.E.R. 2', 300, 38, 72, 81, 69, 97, 8, 'AMD Ryzen 7 9800X3D', 'ASRock B650M Pro RS WiFi', '750 Вт', 'Memory: 16 GB RAM'),
    ('psu-weak', '2026-11-23 20:05+03', 'Indiana Jones and the Great Circle', 300, 55, 62, 98, 71, 61, 32, 'AMD Ryzen 7 9800X3D', 'ASRock B650M Pro RS WiFi', '550 Вт', 'Graphics: RTX 5070'),
    ('no-fps', '2026-11-28 18:25+03', 'PUBG: BATTLEGROUNDS', 60, NULL, 42, 74, 67, 55, 32, 'AMD Ryzen 7 9800X3D', 'ASRock B650M Pro RS WiFi', '750 Вт', ''),
    ('no-sensors', '2026-12-01 20:35+03', 'Apex Legends', 60, 115, 49, 79, NULL, NULL, 32, 'AMD Ryzen 7 9800X3D', 'ASRock B650M Pro RS WiFi', '750 Вт', ''),
    ('unknown-board', '2026-12-03 17:55+03', 'Cyberpunk 2077', 300, 42, 45, 98, 69, 53, 32, 'AMD Ryzen 7 9800X3D', 'Не определена', '', 'Graphics: RTX 5070'),
    ('short', '2026-12-05 21:00+03', 'Counter-Strike 2', 6, 160, 43, 69, 54, 43, 32, 'AMD Ryzen 7 9800X3D', 'ASRock B650M Pro RS WiFi', '750 Вт', ''),
    ('combined', '2026-12-07 18:10+03', 'Hogwarts Legacy', 300, 36, 97, 98, 91, 96, 16, 'AMD Ryzen 7 9800X3D', 'ASRock B650M Pro RS WiFi', '750 Вт', '')
), prepared AS (
    SELECT scenarios.*,
           lower(replace(:'installation_id'::uuid::text, '-', '')) AS owner,
           extract(epoch FROM played_at::timestamptz) AS started
    FROM scenarios
)
INSERT INTO reports (installation, id, started, title, report, samples)
SELECT owner, md5(owner || ':pcpulse-test-2026-v1:' || code), started, title,
       jsonb_build_object(
           'demo', true, 'demo_set', 'basic', 'sample_origin', 'synthetic',
           'generated_at', to_timestamp(started + seconds),
           'duration_seconds', seconds, 'sample_count', jsonb_array_length(points.timeline),
           'context', jsonb_build_object(
               'game_name', title, 'use_gigachat', false,
               'hardware', jsonb_build_object('cpu', installed_cpu, 'gpu', 'NVIDIA GeForce RTX 5060',
                   'vram_gb', 8, 'motherboard', board, 'ram_gb', installed_ram, 'os', 'Windows 11'),
               'constraints', jsonb_build_object('psu', psu, 'resolution', '1920×1080')
           ),
           'game', jsonb_build_object('name', title, 'minimum', '', 'recommended', requirements, 'source', ''),
           'statistics', coalesce(statistics.metrics, '{}'::jsonb), 'timeline', points.timeline,
           'frame_stats', CASE WHEN fps IS NULL THEN jsonb_build_object('available', false)
                               ELSE jsonb_build_object('available', true, 'average_fps', fps,
                                    'one_percent_low_fps', round(fps * 0.81, 1),
                                    'mean_frame_time_ms', round(1000.0 / fps, 2)) END
       ), points.timeline
FROM prepared
CROSS JOIN LATERAL (
    SELECT jsonb_agg(jsonb_strip_nulls(jsonb_build_object(
        'elapsed_seconds', elapsed,
        'cpu_percent', cpu + mod(elapsed, 6) / 2.0 - 1,
        'gpu_percent', gpu + mod(elapsed, 8) / 2.0 - 1,
        'gpu_temp', temp + mod(elapsed, 8) / 4.0,
        'ram_percent', ram + mod(elapsed, 6) / 4.0,
        'fps', fps + mod(elapsed, 8) - 3,
        'frame_time_ms', round(1000.0 / (fps + mod(elapsed, 8) - 3), 2)
    )) ORDER BY elapsed) AS timeline
    FROM generate_series(0, seconds - 1, 2) AS elapsed
) AS points
CROSS JOIN LATERAL (
    SELECT jsonb_object_agg(metric, jsonb_build_object('mean', average, 'max', peak, 'coverage_percent', 100)) AS metrics
    FROM (
        SELECT metric, round(avg(entry.value::numeric), 2) AS average, max(entry.value::numeric) AS peak
        FROM jsonb_array_elements(points.timeline) AS point
        CROSS JOIN LATERAL jsonb_each_text(point) AS entry(metric, value)
        WHERE metric <> 'elapsed_seconds' GROUP BY metric
    ) AS summaries
) AS statistics
ON CONFLICT (installation, id) DO NOTHING;
