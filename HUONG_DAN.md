# Đưa bot quét playlist lên GitHub (tự chạy, không cần bật máy)

GitHub Actions sẽ tự chạy `bot.py --cron` **mỗi giờ một lần**. Mỗi lần nó quét các link trong `playlist.txt`; có thay đổi thì nhắn về Telegram, không có gì thì im lặng.

## 1. Tạo bot Telegram (nếu chưa có)
Trong Telegram, nhắn cho **@BotFather**, gõ `/newbot`, đặt tên rồi lấy **token**.
Sau đó mở bot vừa tạo và bấm **Start**, để bot biết gửi tin cho bạn.

## 2. Tạo repo trên GitHub
1. Vào https://github.com/new
2. Repository name: ví dụ `quet-playlist`
3. Chọn **Private** (riêng tư), rồi bấm **Create repository**.

## 3. Tải file lên
1. Trong repo vừa tạo, bấm **uploading an existing file** (hoặc **Add file → Upload files**).
2. Kéo **toàn bộ nội dung** của thư mục `ban-github` vào trang, gồm thư mục `.github`, `bot.py`, `playlist.txt` và `requirements.txt`.
   Nếu thư mục `.github` không lên được, làm cách này: bấm **Add file → Create new file**, gõ tên `.github/workflows/quet-playlist.yml`, mở file đó trên máy bằng Notepad, chép toàn bộ nội dung rồi dán vào.
3. Bấm **Commit changes**.

## 4. Cất token vào Secret (không để token trong code)
Vào **Settings → Secrets and variables → Actions → New repository secret**:
- Name `BOT_TOKEN`, Secret: dán token từ BotFather.
- Name `CHAT_ID`: để sau (xem bước 5).

## 5. Chạy lần đầu
1. Vào tab **Actions**. Nếu GitHub hỏi thì bấm nút bật workflow.
2. Chọn **Quet playlist → Run workflow**.
3. Chờ khoảng 1–2 phút. Telegram sẽ nhận bảng "VIDEO BỊ XOÁ" đầu tiên.
4. Bấm vào lần chạy, mở bước **Quet 1 luot va bao Telegram**, tìm dòng `Đã liên kết Telegram chat_id=...`. Chép con số đó vào Secret `CHAT_ID`.
   Không bắt buộc, nhưng nên làm để bot không quên bạn.

Từ đó trở đi bot tự chạy mỗi giờ.

## Sửa danh sách theo dõi
Mở `playlist.txt` trên GitHub, bấm hình cây bút, thêm hoặc bớt link (mỗi dòng một link, có thể viết `link | Tên`) rồi bấm Commit. Lần chạy sau sẽ dùng danh sách mới.

## Lưu ý
- **Repo riêng tư** được miễn phí 2.000 phút chạy mỗi tháng. Chạy mỗi giờ thì dùng khoảng 1.500 phút, vừa đủ. Đừng để dày hơn.
- **Repo công khai** thì chạy không giới hạn, có thể đổi lịch thành 15 phút một lần (trong file `.github/workflows/quet-playlist.yml`). Đổi lại, ai cũng xem được danh sách link. Token vẫn an toàn vì nằm trong Secret.
- Giờ chạy của GitHub hay bị trễ 5–30 phút. Đó là bình thường.
- Các lệnh `/add`, `/remove`… gõ qua Telegram **không lưu lâu dài** khi chạy trên GitHub. Muốn sửa danh sách thì sửa `playlist.txt` trên GitHub.
- GitHub chỉ **quét và báo**, không đổ bù video được, vì việc đổ bù cần trình duyệt đã đăng nhập tài khoản cộng tác trên máy bạn.
- Không tải file `state.json` lên. File này do bot tự tạo và tự giữ.
