# utube-to-music (Link2File)

YouTube → MP3 / WAV / MP4 — CLI + web UI **Link2File**.

CLI đọc JSON, tải audio từ YouTube bằng `yt-dlp`, xuất file **MP3 320 kbps** vào thư mục `output/`. Có thể cắt theo giây khi `is_cut` là `true`.

## Yêu cầu

- Python 3
- [yt-dlp](https://github.com/yt-dlp/yt-dlp): `brew install yt-dlp`
- [ffmpeg](https://ffmpeg.org/): `brew install ffmpeg`

## Format JSON

Một bài (object) hoặc nhiều bài (array):

```json
{
  "title": "nhạc mở đầu tiệc",
  "link_youtube": "https://www.youtube.com/watch?v=...",
  "is_cut": false,
  "start_second": "",
  "end_second": ""
}
```

Khi `is_cut` là `true`: `start_second` bắt buộc (số, `mm:ss`, hoặc `hh:mm:ss`). `end_second` để trống = cắt từ `start_second` đến hết bài; nếu có giá trị thì phải lớn hơn `start_second`. Chỉ xuất **một** file MP3 đúng đoạn đó (không tải full rồi để thêm file khác).

Khi `is_cut` là `false`, chỉ xuất **một** file MP3 full theo `title`.

Mỗi lần chạy ghi đè file cũ cùng tên trong `output/` (kể cả `.wav` cũ nếu còn).

Link có `list=` vẫn chỉ tải **một** video (`--no-playlist`).

## Web tool (giao diện)

```bash
python3 web/server.py
```

Mở http://127.0.0.1:8765/ — giao diện **Link2File** (form **MP3**). File nằm trong `output/`.

Web hiện chỉ **MP3** (WAV/MP4 tạm tắt trên UI). CLI vẫn nhận `output_format`: `mp3` | `wav` | `mp4`.

## Deploy (Vercel + Railway)

Convert YouTube cần **yt-dlp** và **ffmpeg** — **không chạy được chỉ trên Vercel static**. Kiến trúc đề xuất:

| Phần | Nơi chạy |
|------|-----------|
| Giao diện `web/` | **Vercel** (repo này, `vercel.json` → `outputDirectory: web`) |
| API `/api/*` | **Railway** (Dockerfile trong repo) |

### Vercel (frontend)

1. Import repo GitHub `utube-to-music`.
2. Giữ `vercel.json` (build `scripts/write-config.js`).
3. Biến môi trường: **`LINK2FILE_API`** = URL public của Railway (không slash cuối), ví dụ `https://your-app.up.railway.app`.

### Railway (API)

1. New project → Deploy from GitHub → repo `utube-to-music`.
2. Dùng `Dockerfile` / `railway.toml` (health: `/api/health`).
3. Biến môi trường (production):
   - **`PUBLIC_API_BASE`** = URL public Railway (không slash cuối).
   - **`ALLOWED_ORIGINS`** = domain Vercel (không `*`).
   - Tuỳ chọn: `MAX_DURATION_SEC`, `RATE_LIMIT_PER_HOUR`, `OUTPUT_TTL_HOURS` (xem Dockerfile).
4. Copy URL Railway → Vercel **`LINK2FILE_API`**.
5. Checklist đầy đủ: **[docs/DEPLOY.md](docs/DEPLOY.md)**.

Web gọi **`POST /api/jobs`** + poll **`GET /api/jobs/:id`** (tránh timeout proxy). Local vẫn có sync `/api/download` khi không `API_ONLY`.

**Railway có miễn phí không?** Có — gói **Free $0** với **~$5 credit/tháng**, service **ngủ khi idle**; hết credit thì dừng đến tháng sau. Vercel host UI **miễn phí**. **Supabase không bắt buộc** (không chạy yt-dlp/ffmpeg).

| Gói / nền tảng | Phù hợp |
|----------------|---------|
| Railway Free + Vercel | Demo public, MP3, clip ngắn |
| Railway Hobby ~$5 | Side project, always-on |
| Render Free | Tương tự Railway (sleep 15 phút, disk tạm) |
| Oracle Always Free VM | Miễn phí lâu, tự admin |
| Local `web/server.py` | Cá nhân, không timeout proxy |

Chi tiết, timeout HTTP ~5 phút, egress: **[docs/HOSTING.md](docs/HOSTING.md)**.

## CLI

```bash
python3 download_wav.py input.example.json
python3 download_wav.py playlist-tiec.json
```

Đọc từ stdin:

```bash
cat input.example.json | python3 download_wav.py -
```

Thư mục output khác:

```bash
python3 download_wav.py input.example.json -o ./output
```

Kết quả in một dòng JSON trên stdout, ví dụ:

```json
{"ok": true, "path": "/path/to/output/nhạc mở đầu tiệc.mp3", "title": "nhạc mở đầu tiệc", "format": "mp3"}
```

## Skills (cho agent)

```bash
npx skills add lwmxiaobei/yt-dlp-skill@yt-dlp -g -y
npx skills add kajisho5/ffmpeg-skill@ffmpeg-skill -g -y
```

- [yt-dlp skill](https://skills.sh/lwmxiaobei/yt-dlp-skill/yt-dlp)
- [ffmpeg-skill](https://skills.sh/kajisho5/ffmpeg-skill/ffmpeg-skill)

## Lưu ý

Chỉ tải nội dung bạn có quyền sử dụng. Một số video có thể bị giới hạn hoặc cần đăng nhập.