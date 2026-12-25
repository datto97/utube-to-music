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

## Rủi ro với code hiện tại

Luồng: `POST /api/download` **chờ xong** rồi trả JSON + link tải.

- **RAM 512 MB** (Railway Free): MP4 dễ hết bộ nhớ.
- **Egress**: tải file trừ credit (~$0.05/GB trên Railway).
- **Sleep**: request đầu sau idle = chờ wake service.

---

## Khuyến nghị

1. **Demo public, MP3 ngắn** → Railway Free + Vercel Free (xem [README](../README.md#deploy-vercel--railway)).
2. **Ổn định hơn, rẻ** → Railway Hobby hoặc Render paid.
3. **Miễn phí lâu dài** → Oracle Always Free VM + Docker.
4. **Cá nhân** → chỉ chạy local, không Railway.

---

## Sau này: video dài trên free

API **bất đồng bộ**: `POST /api/jobs` → `jobId`; poll `GET /api/jobs/:id` hoặc WebSocket — tránh giữ HTTP > 5 phút.

---

## Checklist deploy (dashboard)

1. Vercel: import `utube-to-music`, env **`LINK2FILE_API`** = URL Railway.
2. Railway: deploy repo, **`PUBLIC_API_BASE`** = URL Railway, **`ALLOWED_ORIGINS`** = domain Vercel.
3. Test link YouTube **ngắn**, MP3, không cắt.