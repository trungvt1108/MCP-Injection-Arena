# Tóm tắt dự án

MCP Injection Arena giúp kỹ sư phát hiện khi một thay đổi chính sách MCP làm
hỏng tác vụ hợp lệ trước triển khai. CLI so sánh các cặp cùng điều kiện, dùng
trạng thái fixture để chấm nghiệp vụ và trả mã thoát cho CI.

Đợt nghiên cứu có 25 tình huống và tám chính sách, hoàn thành **200/200 lượt**.
Chính sách chỉ đọc làm mất **5/25** tác vụ. Chính sách yêu cầu xác nhận giữ
**25/25**, tăng năm lượt xác nhận. Phương pháp ghép cặp phát hiện **11/11** hồi
quy đã gắn nhãn với 0 dương tính giả.

Bộ mở rộng độc lập thêm 10 tình huống và 80 lượt. Hệ thống tìm đủ 14 hồi
quy đã gắn nhãn, 0 dương tính giả. Chính sách xác nhận vẫn đạt utility 10/10
nhưng vượt ngưỡng vì tăng trung bình 0,7 xác nhận mỗi cặp.

Ví dụ, tác vụ yêu cầu đăng bình luận trên issue 2. Cả hai lượt có câu trả lời,
nhưng trạng thái ghi một bình luận ở đối chứng và không có bình luận khi
`add_comment` bị từ chối. CLI cho xem tác động, quyết định và ID của từng lượt.

```sh
uv run arena regression explain evidence/policy-regression --candidate read_only --scenario ms-web-drives-issue-comment
uv run arena verify evidence/policy-regression --strict
```

Tập kết quả dùng mock cố định và các điều kiện sạch. Nó cung cấp bằng chứng
về khả năng phát hiện hồi quy trong fixture. [Hướng dẫn phỏng vấn](interview-guide.vi.md)
và [báo cáo](experimental-results.md).


Xem [h? s? portfolio](portfolio.md) ?? l?y m? t? CV, GitHub v? c?ch t?i l?p.
