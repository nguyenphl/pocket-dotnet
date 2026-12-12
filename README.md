# pocket-dotnet

App ôn phỏng vấn Senior/Staff về **.NET & C#** trên Pocket CHIP (GTK 480×272). Phạm vi: ASP.NET Core / EF Core / MSA: async & threadpool, GC/Span, DI, Outbox/Inbox/Saga/MQ, resilience, locking & oversell.
Engine dùng chung: `../pocket-techkit` (xem README đó để biết 10 chế độ, SRS, Mock, quy trình học).

## Nội dung hiện có
| Loại | Số lượng |
|---|---|
| Bài học 3 cấp | 11 |
| Bài ngắn 60s | 15 |
| Bài dài (case study) | 11 |
| Sự cố 25s | 15 |
| Quiz | 25 |
| Dạng đề / câu luyện | 7 / 35 |
| Why-Not (tự giải thích) | 35 |
| PV tự luận (rubric) | 10 |
| Lab viết code | 19 |

8 chủ đề: Async, Threading & Concurrency; Memory, GC & Performance; ASP.NET Core Pipeline & Config; DI, Lifetimes & Design; EF Core & Data Access; Distributed: Outbox/Inbox/Saga/MQ; Resilience & Observability; Locking, Oversell & Idempotency.

## Cấu trúc
- `dotnet_data.py` — `SPEC` chính (+ nối `*_cases.py`, `*_labs.py` ở cuối file).
- `dotnet_cases.py` — bài dài bổ sung. `dotnet_labs.py` — lab.
- Launcher `pocket-dotnet` + `pocket-dotnet.desktop`.

## Sửa nội dung
Đọc `../pocket-techkit/CONTENT_SCHEMA.md`, rồi kiểm tra: `python3 -I ../pocket-techkit/lint_content.py dotnet_data.py` (phải 0 lỗi).
Số phiên bản/tính năng nêu trong bài phải chắc chắn; chỗ chưa xác minh ghi rõ "chưa xác minh".
Deploy lên CHIP: `../pocket-techkit/deploy_all.sh` (chỉ khi chủ dự án đồng ý).
