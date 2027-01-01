# YouTube trên máy chủ cloud (Railway)

YouTube thường **chặn IP datacenter** với lỗi:

`Sign in to confirm you're not a bot`

Đó **không phải lỗi code** — máy chủ Railway không phải trình duyệt của bạn. Một số bài (remix, VEVO, bản quyền chặt) fail nhiều hơn.

## Cách dùng

| Cách | Khi nào |
|------|--------|
| **Local** `python3 web/server.py` | Remix / bài hay bị chặn — tải trên máy bạn |
| **Video khác** trên web public | Đôi khi vẫn OK trên Railway |
| **Cookie YouTube** trên Railway | Cần tải remix trên web public |

## Cookie trên Railway (tùy chọn)

1. Trên máy bạn, export cookie YouTube dạng **Netscape** (`cookies.txt`) theo [yt-dlp wiki](https://github.com/yt-dlp/yt-dlp/wiki/Extractors#exporting-youtube-cookies) (extension hoặc `yt-dlp --cookies-from-browser chrome`).
2. Mã hóa base64 (Mac):

```bash
base64 -i cookies.txt | tr -d '\n' | pbcopy
```

3. Railway → **Variables** → thêm **`YTDLP_COOKIES_B64`** = chuỗi vừa copy (một dòng).
4. Redeploy service.

Cookie **hết hạn** sau vài tuần — export lại khi lỗi bot quay lại.

**Không** commit `cookies.txt` lên GitHub.

## Biến khác

| Biến | Mặc định trên Docker |
|------|----------------------|
| `YTDLP_PLAYER_CLIENTS` | `tv_embedded,web,mweb` (thử lần lượt khi bot block) |
| `YTDLP_COOKIE_FILE` | Đường dẫn file trong container (nếu mount volume) |

## Dung lượng / pháp lý

Chỉ tải nội dung bạn có quyền dùng. Cookie gắn tài khoản Google của bạn — bảo vệ biến Railway như mật khẩu.