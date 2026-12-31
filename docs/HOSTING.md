# Hosting: Railway có miễn phí? Chọn bên nào?

## Tóm tắt

| Thành phần | Miễn phí? |
|------------|-----------|
| **Vercel** (UI Link2File) | Có — static `web/` |
| **Railway Free** (API yt-dlp + ffmpeg) | **$0/tháng**, **~$5 credit resource/tháng**, không bắt buộc thẻ; service **ngủ** khi idle |
| **Supabase** | Không cần cho MVP — **không** thay máy chủ convert |

Convert public trên **free PaaS** chỉ hợp **ít người dùng**, **clip ngắn**, chấp nhận **cold start** và đôi khi **timeout**.

---

## So sánh nền tảng

| Nền tảng | Chi phí | Docker + ffmpeg | Sleep / cold start | Link2File |
|----------|---------|-----------------|--------------------|-----------|
| Railway Free | $5 credit/tháng | Có (`Dockerfile`) | Ngủ ~5–10 phút idle | HTTP proxy **~5 phút** không data → `POST /api/download` đồng bộ dễ fail video dài |
| Railway Hobby | ~$5/tháng (+ $5 usage) | Có | Always-on | Ổn side project; vẫn giới hạn proxy + egress |
| Render Free | 750 giờ/tháng | Có | Sleep 15 phút, wake ~1 phút | `output/` **tạm** — mất khi restart/sleep |
| Render Paid | từ ~$7/tháng | Có | Không sleep | Ổn hơn nếu trả phí |
| Oracle Always Free VM | $0 (VM ARM) | Tự Docker | Không sleep nếu giữ VM | Miễn phí lâu dài; tự quản trị |
| Local `python3 web/server.py` | $0 | Có | — | Tốt nhất nếu chỉ dùng cá nhân |

Tài liệu: [Railway Free](https://docs.railway.com/pricing/free-plan), [Railway HTTP limits](https://docs.railway.com/networking/public-networking/specs-and-limits), [Render Free](https://render.com/docs/free).

---

## API trên cloud

- **`POST /api/jobs`** → `jobId` (202); **`GET /api/jobs/:id`** → poll đến `done` / `failed`.
- **`POST /api/download`**: tắt khi `API_ONLY=1` (production Docker).
- Giới hạn (env mặc định Docker): **MP3**, `MAX_DURATION_SEC=1200`, `RATE_LIMIT_PER_HOUR=10`, `OUTPUT_TTL_HOURS=24`.

Rủi ro còn lại:

- **RAM 512 MB** (Railway Free): video dài vẫn dễ OOM.
- **Egress**: tải file trừ credit (~$0.05/GB trên Railway).
- **Sleep** (chỉ Free): request đầu sau idle = chờ wake — dùng **Hobby** cho stable public.

Checklist deploy: **[DEPLOY.md](./DEPLOY.md)**.

---

## Khuyến nghị

1. **Demo public, MP3 ngắn** → Railway Free + Vercel Free (xem [README](../README.md#deploy-vercel--railway)).
2. **Ổn định hơn, rẻ** → Railway Hobby hoặc Render paid.
3. **Miễn phí lâu dài** → Oracle Always Free VM + Docker.
4. **Cá nhân** → chỉ chạy local, không Railway.

---

---

## Checklist deploy (dashboard)

Xem **[DEPLOY.md](./DEPLOY.md)** (Railway Hobby, CORS, domain, UptimeRobot, smoke test).