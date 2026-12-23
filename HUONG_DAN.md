# Quét playlist tự động (nhóm ilay)

GitHub Actions chạy `quet_github.py` **30 phút một lần**. Script quét mọi playlist trong `playlist.txt`, rồi ghi kết quả vào:
- `ket_qua.md`: bảng để người xem, liệt kê playlist nào đang có video bị xoá.
- `ket_qua.json`: để Claude trên máy đọc. Thấy playlist nào **mới mất thêm** video, Claude dùng tài khoản đổ (Cốc Cốc) để đổ bù.

Script chỉ tạo commit mới khi có thay đổi, nên không có gì mới thì lịch sử repo vẫn gọn. Không cần token, không dùng Telegram.

## Sửa danh sách theo dõi
Mở `playlist.txt`, bấm hình cây bút, thêm hoặc bớt dòng rồi bấm Commit. Mỗi dòng có dạng:
```
https://www.youtube.com/playlist?list=PLxxxxxxxx | Tên phim
```
**Không** dán link có đuôi `&jct=...`. Đó là mã mời cộng tác, không được để lộ.

## Chạy tay
Vào tab **Actions → Quet playlist → Run workflow**.

## Lưu ý
- Giờ chạy của GitHub hay bị trễ 5–30 phút.
- Repo công khai mà 60 ngày không có commit nào thì GitHub tự tắt lịch. Khi đó vào tab Actions bấm bật lại. Claude trên máy cũng sẽ báo nếu thấy kết quả quá cũ.
- `bot.py` là bot gốc, dùng kèm Telegram. Lịch quét hiện tại không cần nó chạy riêng, chỉ dùng lại các hàm quét bên trong.
