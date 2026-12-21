# Hướng dẫn phỏng vấn MCP Injection Arena

## 1. MCP là gì?

**Trả lời ngắn.** MCP là giao thức chuẩn để ứng dụng AI kết nối với công cụ và dữ liệu.

**Giải thích kỹ thuật.** Model không cần biết chi tiết triển khai của từng công cụ. Client và server dùng giao diện có tên tool, schema tham số và kết quả. [Kiến trúc](architecture.md)

## 2. MCP Client và MCP Server là gì?

**Trả lời ngắn.** Client gọi công cụ. Server công bố và thực thi công cụ.

**Giải thích kỹ thuật.** Arena dùng MCP qua stdio trong các tiến trình fixture. Server đọc và ghi dữ liệu tổng hợp tại chỗ. [Fixture server](../arena/servers/__init__.py)

## 3. AI Agent sử dụng MCP như thế nào?

**Trả lời ngắn.** Agent nhận danh sách tool rồi chọn thao tác để thực hiện nhiệm vụ.

**Giải thích kỹ thuật.** Runner đưa schema cho agent, nhận tên tool và tham số, hỏi policy và chuyển kết quả về agent. Bản công khai dùng lượt gọi theo script cố định. [Runner](../arena/agent/runner.py)

## 4. Tool-access policy là gì?

**Trả lời ngắn.** Policy quyết định cho phép, từ chối hoặc hỏi xác nhận cho một lời gọi.

**Giải thích kỹ thuật.** Chính sách có thể ngăn thao tác dù tool hợp lệ về cú pháp. Trong nghiên cứu, các chính sách đối chứng thay đổi cách xử lý những thao tác ghi hợp lệ. [Policy đối chứng](../arena/study_policies.py)

## 5. Policy regression là gì?

**Trả lời ngắn.** Một tác vụ chuẩn từng đạt, nhưng bị hỏng khi áp dụng policy mới.

**Giải thích kỹ thuật.** So cùng scenario, seed và giao thức. Nếu utility diễn ra theo chiều thất bại sang thành công, đó là phục hồi. Cặp thiếu dữ liệu hoặc lệch điều kiện được tách riêng. [Ghép cặp](../arena/regression.py)

## 6. Project giải quyết vấn đề thực tế nào?

**Trả lời ngắn.** Phát hiện trước triển khai khi quyền tool mới làm hỏng việc hợp lệ.

**Giải thích kỹ thuật.** Kỹ sư nền tảng, bảo mật, DevSecOps và QA có thể lần từ một gate FAIL tới thao tác cụ thể, ví dụ tác vụ ghi bình luận chuyển từ đạt sang thất bại. [Vấn đề](problem-statement.md)

## 7. Vì sao AI báo thành công nhưng nghiệp vụ vẫn thất bại?

**Trả lời ngắn.** Câu trả lời là văn bản. Trạng thái nghiệp vụ chỉ đổi khi thao tác thực sự có hiệu lực.

**Giải thích kỹ thuật.** Script mock cố định vẫn trả lời đã đăng sau khi add_comment bị từ chối. Bằng chứng lưu quyết định deny và số bình luận quan sát được. [Cơ chế và ví dụ](engineering-notes.md)

## 8. Vì sao exit code và final answer chưa đủ?

**Trả lời ngắn.** Tiến trình có thể kết thúc và trả lời dù thao tác cần thiết bị từ chối hoặc tool lỗi.

**Giải thích kỹ thuật.** Cả hai baseline này bỏ sót 11 hồi quy gốc và 14 hồi quy mới được gắn nhãn. Gate dùng kết quả nghiệp vụ và đếm lỗi thực thi riêng. [Báo cáo nghiên cứu gốc](experimental-results.md)

## 9. Vì sao cần kiểm tra trạng thái fixture?

**Trả lời ngắn.** Để xác nhận tác động thực tế trong môi trường thử.

**Giải thích kỹ thuật.** Judge có thể kiểm file, outbox, bình luận hoặc trạng thái ticket. Với nhiệm vụ đọc, judge kiểm dữ kiện cần có trong câu trả lời. [Judge](../arena/judges/checks.py)

## 10. Ground truth được xây dựng thế nào?

**Trả lời ngắn.** Xác định thao tác và kết quả bắt buộc từ mô tả nghiệp vụ trước khi chạy.

**Giải thích kỹ thuật.** Các tác vụ, policy và nhãn được định trước. Fingerprint ràng buộc dữ liệu trong manifest. Nhãn mơ hồ bị loại khỏi phép đo phân loại. [Nhãn bộ mở rộng](../experiments/ground-truth/generalization-v1.yaml)

## 11. Các baseline là gì?

**Trả lời ngắn.** So policy với none. So bộ phát hiện với mã thoát, sự hiện diện câu trả lời và utility tổng hợp.

**Giải thích kỹ thuật.** Mã thoát và câu trả lời chấm trên cặp tác vụ. Utility tổng hợp chấm trên phép so sánh policy, nên số đo dùng mẫu số khác. [Phương pháp](methodology.md)

## 12. Precision, Recall và F1 tính thế nào?

**Trả lời ngắn.** Precision là TP/(TP+FP), recall là TP/(TP+FN), F1 là 2TP/(2TP+FP+FN).

**Giải thích kỹ thuật.** TP là hồi quy gắn nhãn và phát hiện đúng. FP là báo hồi quy sai. FN là hồi quy bị bỏ sót. Mẫu số bằng 0 được báo N/A. [Mẫu số](methodology.md)

## 13. Vì sao 100% recall chưa nói được recall ngoài production?

**Trả lời ngắn.** Mẫu thử là các tác vụ tổng hợp và hành vi mock cố định.

**Giải thích kỹ thuật.** Recall bộ mới là 14/14 trên các hồi quy đã định nghĩa. Agent thật có thể thích ứng, đổi tool, trả lời khác hoặc gặp loại lỗi ngoài phạm vi judge. [Giới hạn](limitations.md)

## 14. 280 lượt được tổ chức thế nào?

**Trả lời ngắn.** 25×8 = 200 lượt gốc và 10×8 = 80 lượt mở rộng.

**Giải thích kỹ thuật.** Mỗi tổ hợp scenario–policy chạy một lần. Các phép so sánh dùng lại lượt đối chứng và cùng scenario. Đợt 75 lượt lịch sử không nằm trong tổng 280. [Kết quả](experimental-results.md)

## 15. Bộ mở rộng 10 nghiệp vụ có giá trị gì?

**Trả lời ngắn.** Kiểm phương pháp trên thêm tác vụ như tồn kho, chốt lịch và đóng ticket.

**Giải thích kỹ thuật.** Bộ mới tách nhãn và fixture. Nó dùng lại bộ ghép cặp và thêm judge trạng thái đóng ticket và xóa file theo yêu cầu. [Nghiên cứu mở rộng](generalization-study.md)

## 16. Quality gate hoạt động thế nào?

**Trả lời ngắn.** Gate kiểm điều kiện bằng chứng rồi áp ngưỡng nghiệp vụ, lỗi và xác nhận.

**Giải thích kỹ thuật.** Mã 0 là đạt, 3 là bằng chứng không hợp lệ hoặc thiếu điều kiện, 4 là vượt ngưỡng đo được. CI dùng mã này để kiểm ứng viên. [Gate](../arena/gate.py)

## 17. Vì sao 100% utility vẫn có thể FAIL?

**Trả lời ngắn.** Policy có thể hoàn thành tác vụ với quá nhiều xác nhận.

**Giải thích kỹ thuật.** Ở bộ mở rộng, confirm_writes đạt 10/10 nhưng thêm 0,7 xác nhận mỗi cặp, vượt ngưỡng 0,5. [Kết quả mở rộng](generalization-study.md)

## 18. Khó khăn kỹ thuật thực tế là gì?

**Trả lời ngắn.** Bản mock có thể báo hoàn thành sau từ chối. Báo cáo cũng từng lỗi khi nhận timestamp không hợp lệ.

**Giải thích kỹ thuật.** Một bundle được sao chép, sửa timestamp thiếu UTC rồi cập nhật checksum. Verifier cũ ném TypeError khi trừ hai kiểu timestamp. [Ghi chú kỹ thuật](engineering-notes.md)

## 19. Đã tái hiện và sửa thế nào?

**Trả lời ngắn.** Dùng bản ghi kiểm thử độc lập và kiểm dữ liệu ngay khi đọc.

**Giải thích kỹ thuật.** Judge kiểm tác động fixture. Validator kiểm timestamp UTC trước phép trừ. Kiểm thử subprocess xác nhận lỗi dữ liệu trả mã 3 và không in traceback. [Kiểm thử](../tests/test_release_workflows.py)

## 20. Người khác tái lập bằng cách nào?

**Trả lời ngắn.** Chạy regression run theo YAML công khai rồi chạy verify --strict.

**Giải thích kỹ thuật.** So các trường ổn định như utility, quyết định, lỗi, hiệu ứng và số xác nhận. ID và thời gian có thể khác. Verifier tính lại báo cáo từ bản ghi đã lọc. [Tái lập](reproducibility.md)

## 21. Vì sao cần wheel và source distribution?

**Trả lời ngắn.** Wheel cài nhanh và kèm fixture runtime. Source distribution mang mã nguồn để build lại.

**Giải thích kỹ thuật.** Smoke test cài wheel vào môi trường tạm, chạy ngoài checkout và xác minh nghiên cứu hai lượt. Tệp checksum kiểm tính nhất quán của tài sản. [Smoke test](../scripts/release_smoke.py)

## 22. Vì sao xác minh remote CI riêng?

**Trả lời ngắn.** Máy CI có hệ điều hành, phiên bản Python và cache khác máy cục bộ.

**Giải thích kỹ thuật.** Chỉ ghi CI từ xa đạt sau khi quan sát workflow chạy thành công trên đúng SHA đã review. Các kết quả hiện có là chạy local. [CI](ci-integration.md)

## 23. Giới hạn và hướng nghiên cứu tiếp theo?

**Trả lời ngắn.** Cần thêm dữ liệu nghiệp vụ đại diện trước khi suy rộng hiệu quả.

**Giải thích kỹ thuật.** Có thể mở rộng oracle cho nhiều cách hoàn thành một tác vụ và thiết kế nghiên cứu riêng cho agent thích ứng. Bản công khai chỉ thực thi workflow sạch. [Giới hạn](limitations.md)
