# Production deploy — Link2File (Vercel Free + Railway Free)

Stack **$0**: UI trên **Vercel Free**, API trên **Railway Free** (~$5 credit/tháng, service **ngủ khi idle**). Làm theo thứ tự bên dưới.

## Giới hạn Railway Free (đọc trước)

| Hiện tượng | Cách xử lý |
|------------|------------|
| **Ngủ** sau ~5–10 phút không ai gọi | Request đầu sau idle chờ **30s–1 phút** (wake) — thử lại. UptimeRobot ping `/api/health` giữ service “ấm” (vẫn tốn credit). |
| **~$5 credit/tháng** hết | Service dừng đến tháng sau; ít user + clip ngắn thường đủ demo. |
| **RAM 512 MB** | Chỉ **MP3**, clip **ngắn**; video dài dễ OOM. |
| **Egress** | Mỗi lần user tải file trừ credit. |

UI đã dùng **job async** (`/api/jobs`) — convert dài không giữ một HTTP request 5 phút như trước. Vẫn nên **`MAX_DURATION_SEC=600`** (10 phút) trên Free.

---

## Bước 1 — GitHub

Repo: https://github.com/datto97/utube-to-music — nhánh `main`.

---

## Bước 2 — Railway Free (API)

1. Vào https://railway.app → đăng nhập GitHub.
2. **New Project** → **Deploy from GitHub repo** → chọn **`utube-to-music`**.
3. **Không** cần upgrade Hobby — giữ **Free** (Workspace / Plan = Free).
4. Service build từ **Dockerfile** ([`railway.toml`](../railway.toml), health `/api/health`).
5. **Settings → Networking** → **Generate Domain** → copy URL, ví dụ  
   `https://utube-to-music-production-xxxx.up.railway.app`  
   Gọi là **`API_URL`** (không có `/` cuối).
6. **Variables** (service → **Variables**):

| Biến | Giá trị (Free khuyến nghị) |
|------|----------------------------|
| `PUBLIC_API_BASE` | = `API_URL` |
| `ALLOWED_ORIGINS` | **URL Vercel** (UI), ví dụ `https://utube-to-music.vercel.app` — **không** dùng URL Railway. Sai → **Failed to fetch**. Test tạm: `*` |
| `MAX_DURATION_SEC` | `600` (10 phút) |
| `RATE_LIMIT_PER_HOUR` | `10` |
| `OUTPUT_TTL_HOURS` | `24` |

`API_ONLY=1` đã set trong Dockerfile.

7. Kiểm tra:

```bash
curl -sS "API_URL/api/health"
```

→ `"ok": true`, `"yt_dlp": true`, `"ffmpeg": true`.

---

## Bước 3 — Vercel Free (UI)

1. https://vercel.com → **Add New → Project** → import **`utube-to-music`**.
2. Giữ cấu hình từ [`vercel.json`](../vercel.json) (build `scripts/write-config.js`, output `web`).
3. **Environment Variables** (Production):
   - `LINK2FILE_API` = **`API_URL`** (cùng Railway).
4. **Deploy** → copy URL, ví dụ `https://utube-to-music.vercel.app` → **`WEB_URL`**.

5. Quay lại Railway → sửa **`ALLOWED_ORIGINS`** = **`WEB_URL`** (không slash cuối) → redeploy.

---

## Bước 4 — Smoke test (clip ngắn)

Trên **`WEB_URL`**:

1. Video **&lt; 2 phút**, MP3, không cắt → Chuyển đổi → Tải xuống.
2. Lần đầu sau khi API ngủ: có thể chậm — đợi hoặc mở `API_URL/api/health` trước.
3. DevTools: không lỗi CORS; thấy `POST .../api/jobs` rồi `GET .../api/jobs/...`.

---

## Bước 5 — (Tuỳ chọn) Giữ API không ngủ hoàn toàn

UptimeRobot (free): monitor `API_URL/api/health` mỗi **5 phút**. Giảm cold start, **nhưng tiêu credit** Railway. Demo nhỏ: có thể bỏ qua.

---

## Bước 6 — (Tuỳ chọn) Custom domain

| Host | Trỏ tới |
|------|---------|
| `yourdomain.com` | Vercel |
| `api.yourdomain.com` | Railway |

Cập nhật `PUBLIC_API_BASE`, `ALLOWED_ORIGINS`, `LINK2FILE_API` → redeploy cả hai.

---

## Khi nào nên lên Hobby (~$5/tháng)

Nhiều người dùng, cần **always-on**, clip **10–20 phút** ổn định, hoặc hết credit Free mỗi tháng → Railway **Hobby**. Cùng env, chỉ đổi plan.

---

## API (frontend)

| Method | Path |
|--------|------|
| POST | `/api/jobs` → `jobId` |
| GET | `/api/jobs/:id` |
| GET | `/api/file/:name` |

Chi tiết so sánh nền tảng: [HOSTING.md](./HOSTING.md).

**YouTube “bot” / remix không tải được trên Railway:** [YOUTUBE-CLOUD.md](./YOUTUBE-CLOUD.md).