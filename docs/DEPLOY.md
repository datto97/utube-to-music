# Production deploy — Link2File (stable public)

Checklist cho **Vercel (UI)** + **Railway Hobby (API)**. Làm lần lượt; dùng URL staging (`*.vercel.app`, `*.up.railway.app`) trước khi gắn domain.

## 1. GitHub

- Repo: [datto97/utube-to-music](https://github.com/datto97/utube-to-music)
- Nhánh `main` phải chứa job API (`POST /api/jobs`, `GET /api/jobs/:id`).

## 2. Railway (API)

1. [railway.app](https://railway.app) → New project → Deploy from GitHub → `utube-to-music`.
2. Plan: **Hobby** (~$5/tháng) — always-on, phù hợp public ổn định.
3. Build dùng [`Dockerfile`](../Dockerfile) / [`railway.toml`](../railway.toml); health: `GET /api/health`.
4. **Variables** (Settings → Variables):

| Biến | Ví dụ | Ghi chú |
|------|--------|--------|
| `PUBLIC_API_BASE` | `https://api.example.com` | URL public API, **không** slash cuối |
| `ALLOWED_ORIGINS` | `https://link2file.example.com,https://www.link2file.example.com` | **Không** dùng `*` production |
| `API_ONLY` | `1` | Mặc định trong Dockerfile |
| `MAX_DURATION_SEC` | `1200` | ~20 phút/clip |
| `RATE_LIMIT_PER_HOUR` | `10` | / IP |
| `OUTPUT_TTL_HOURS` | `24` | Xóa file cũ trong `output/` |

5. **Networking** → Generate domain hoặc custom domain (CNAME `api.` → Railway).
6. Verify: `curl -sS https://<api>/api/health` → `{"ok":true,...}`.

## 3. Vercel (frontend)

1. Import `utube-to-music`; giữ [`vercel.json`](../vercel.json).
2. **Environment** (Production):
   - `LINK2FILE_API` = giá trị `PUBLIC_API_BASE` (cùng URL API).
3. Redeploy sau khi đổi env.
4. (Tuỳ chọn) **Domains** → domain chính; thêm `www` redirect.

## 4. Custom domain (HTTPS)

| Host | Chỉ vào |
|------|---------|
| `link2file.example.com` | Vercel |
| `api.link2file.example.com` | Railway |

Sau khi gắn domain: cập nhật `ALLOWED_ORIGINS`, `PUBLIC_API_BASE`, `LINK2FILE_API` → redeploy cả hai.

## 5. UptimeRobot (giám sát)

1. [uptimerobot.com](https://uptimerobot.com) — monitor HTTP(s):
   - `https://<api>/api/health` — interval 5 phút.
   - `https://<vercel-domain>/` — interval 5 phút.
2. Alert email khi down.

## 6. Smoke test (sau mỗi deploy)

- [ ] Health API 200.
- [ ] Mở UI từ Vercel — không lỗi CORS trong DevTools.
- [ ] Video **&lt; 2 phút**, MP3, không cắt → job xong → tải được.
- [ ] Bật **cắt đoạn** (vài chục giây) → file đúng đoạn.
- [ ] Video gần giới hạn (~15–20 phút) hoặc clip dài — job **không** 504 giữa chừng (UI poll đến `done`).
- [ ] Gửi &gt;10 request/giờ từ một IP → **429** + message tiếng Việt.

## 7. API contract (frontend)

| Method | Path | Mô tả |
|--------|------|--------|
| POST | `/api/jobs` | Body = một bài JSON → `202` + `jobId` |
| GET | `/api/jobs/:id` | `pending` / `running` / `done` / `failed` |
| GET | `/api/file/:name` | Tải file sau khi `done` |
| POST | `/api/download` | **410** khi `API_ONLY=1` (local UI vẫn dùng được) |

Chi tiết hosting/free tier: [HOSTING.md](./HOSTING.md).