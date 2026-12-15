# Tài liệu tích hợp: PMQLNS → Identity Management Service (IMS)

| | |
|---|---|
| **Đối tượng** | Đội phát triển phần mềm quản lý nhân sự (PMQLNS / HRM) |
| **Mục đích** | Đẩy dữ liệu nhân viên từ PMQLNS sang IMS. IMS sẽ tự tạo, sửa, khoá tài khoản trên SSO (Keycloak) và các ứng dụng như HIS, LIS… |
| **Phiên bản hợp đồng** | 1.0 |
| **Môi trường demo** | `demo/hrm-sso-sync`: chạy `docker compose up -d --build`, xem [README](../README.md) |

---

## 1. Nguyên tắc chung

1. **PMQLNS là nguồn dữ liệu gốc duy nhất.** Thông tin nhân viên chỉ được sửa ở PMQLNS. SSO và các ứng dụng không cho người dùng tự sửa các trường này.
2. **PMQLNS chỉ cần làm việc với IMS.** PMQLNS không gọi Keycloak, HIS hay LIS, và không cần biết các hệ thống đó tồn tại.
3. **PMQLNS không lưu và không gửi mật khẩu.** Mật khẩu do SSO quản lý. PMQLNS chỉ được *yêu cầu* đặt lại mật khẩu (xem mục 4).
4. **Mỗi sự kiện mang ảnh chụp đầy đủ của nhân viên**, không chỉ phần thay đổi. Nhờ vậy IMS có thể xử lý lại hay nhận trùng mà kết quả không đổi.
5. **Không xoá nhân viên.** Khi nghỉ việc thì chuyển `status = "Terminated"` để giữ lịch sử (ví dụ ai đã ký hồ sơ nào).

```text
PMQLNS ──(sự kiện)──▶ IMS ──┬──▶ Keycloak (SSO): tạo/sửa/khoá user, gán thuộc tính, đặt mật khẩu tạm
                            ├──▶ HIS  (chỉ khi nhân viên được phép dùng HIS)
                            └──▶ LIS  (chỉ khi nhân viên được phép dùng LIS)
```

---

## 2. Hợp đồng dữ liệu nhân viên (`employee`)

JSON dùng **camelCase**, mã hoá UTF-8.

| Trường | Kiểu | Bắt buộc | Quy tắc | Trên SSO (attribute / claim) |
|---|---|:-:|---|---|
| `code` | string | ✔ | Mã nhân viên, duy nhất, **không đổi** sau khi tạo | `hr_code` |
| `username` | string | ✔ | `^[a-z0-9._-]{3,50}$`, chữ thường, duy nhất, **không đổi** sau khi tạo. Đây là tên đăng nhập SSO. | `username` / `preferred_username` |
| `firstName` | string | ✔ | Tên, ví dụ "An" | `firstName` / `given_name` |
| `lastName` | string | ✔ | Họ và tên đệm, ví dụ "Nguyễn Văn" | `lastName` / `family_name` |
| `email` | string | ✔ | Email hợp lệ, **duy nhất** trong toàn hệ thống. Có thể dùng để đăng nhập. | `email` |
| `phone` | string | | `^\+?[0-9]{9,15}$`, ví dụ `0901234567` hoặc `+84901234567` | `phone_number` |
| `departmentCode` | string | Khuyến nghị | Mã phòng ban, viết HOA, ổn định (đổi tên phòng ban thì **giữ nguyên mã**) | `department_code` |
| `departmentName` | string | | Tên phòng ban để hiển thị | `department_name` |
| `titleCode` | string | Khuyến nghị | Mã chức danh, viết HOA, ổn định | `title_code` |
| `titleName` | string | | Tên chức danh để hiển thị | `title_name` |
| `allowedApps` | string[] | ✔ (được để rỗng) | Danh sách **mã ứng dụng** nhân viên được dùng, viết HOA, lấy từ danh mục ứng dụng (mục 2.2). Mảng rỗng nghĩa là có tài khoản SSO nhưng không vào được ứng dụng nào. | `allowed_apps` (nhiều giá trị) |
| `status` | string | ✔ | `Active` hoặc `Terminated` | `enabled` = true / false |

Ví dụ:

```json
{
  "code": "NV001",
  "username": "an.nguyen",
  "firstName": "An",
  "lastName": "Nguyễn Văn",
  "email": "an.nguyen@benhvien.vn",
  "phone": "0901000001",
  "departmentCode": "KNOI",
  "departmentName": "Khoa Nội",
  "titleCode": "BS",
  "titleName": "Bác sĩ",
  "allowedApps": ["HIS", "LIS"],
  "status": "Active"
}
```

### 2.1 Ý nghĩa của trạng thái và quyền ứng dụng

| Tình huống | Trên SSO | Trên ứng dụng X |
|---|---|---|
| `Active` và `"X"` có trong `allowedApps` | Bật | Tạo hoặc cập nhật tài khoản, **hoạt động** |
| `Active` nhưng `"X"` bị bỏ khỏi `allowedApps` | Bật (vẫn vào được các app khác) | Tài khoản bị **khoá** (`active = false`). Nếu chưa từng có tài khoản thì không tạo. |
| `Terminated` | **Khoá** và huỷ mọi phiên đăng nhập | Mọi tài khoản bị **khoá** |
| Từ `Terminated` về lại `Active` | Bật lại | Mở lại các app có trong `allowedApps` |

### 2.2 Danh mục mã ứng dụng

Mã ứng dụng do **đội SSO/IMS cấp** khi đăng ký một ứng dụng vào SSO (xem tài liệu [TICH_HOP_UNG_DUNG_SSO.md](TICH_HOP_UNG_DUNG_SSO.md)). PMQLNS cần có một danh mục để người dùng chọn, và chỉ gửi các mã nằm trong danh mục này.

| Mã | Tên | Ghi chú |
|---|---|---|
| `HIS` | Hệ thống thông tin bệnh viện | Nhận tài khoản qua REST API riêng |
| `LIS` | Hệ thống xét nghiệm | Nhận tài khoản qua SCIM 2.0 |
| `EDOC199` | (ví dụ) | Thêm khi ứng dụng đăng ký xong |

Khi có ứng dụng mới, đội SSO thông báo mã mới, PMQLNS chỉ cần thêm vào danh mục. Trong demo, danh mục được cấu hình bằng biến `Apps__N__Code` / `Apps__N__Name` của service `hrm`.

### 2.3 Danh mục phòng ban và chức danh

- Mã (`departmentCode`, `titleCode`) là **khoá** để các ứng dụng phân quyền. Không dùng tên để phân quyền.
- Đổi tên phòng ban hoặc chức danh thì **không đổi mã**.
- Nếu buộc phải đổi mã (ví dụ sáp nhập khoa), báo trước cho đội SSO và các ứng dụng để họ cập nhật bảng phân quyền. Sau đó PMQLNS phát sự kiện `employee.upserted` cho **toàn bộ** nhân viên bị ảnh hưởng.

---

## 3. Định dạng sự kiện

Mọi sự kiện, dù gửi qua RabbitMQ hay HTTP, có cùng một cấu trúc:

```json
{
  "eventId": "6f1c2a7e-3a55-4b1e-9d6f-1b8e0c4a2f10",
  "type": "employee.upserted",
  "occurredAt": "2026-12-15T02:15:30Z",
  "employee": { ...ảnh chụp đầy đủ như mục 2... }
}
```

| Trường | Quy tắc |
|---|---|
| `eventId` | Chuỗi duy nhất cho **mỗi sự kiện**, nên dùng UUID. **Gửi lại thì giữ nguyên `eventId`**: IMS dựa vào đó để bỏ qua sự kiện trùng. |
| `type` | `employee.upserted` hoặc `employee.password_reset_requested` |
| `occurredAt` | Thời điểm thay đổi, giờ UTC, định dạng ISO 8601 |
| `employee` | Ảnh chụp đầy đủ **tại thời điểm thay đổi**, kể cả các trường không đổi |

---

## 4. Khi nào phát sự kiện

| Thao tác trên PMQLNS | `type` | Ghi chú |
|---|---|---|
| Thêm nhân viên | `employee.upserted` | `status = "Active"` |
| Sửa họ tên, email, SĐT, phòng ban, chức danh | `employee.upserted` | |
| Cấp hoặc thu hồi quyền dùng ứng dụng | `employee.upserted` | Gửi lại toàn bộ `allowedApps` mới |
| Cho nghỉ việc | `employee.upserted` | `status = "Terminated"` |
| Nhận lại nhân viên đã nghỉ | `employee.upserted` | `status = "Active"` |
| Yêu cầu đặt lại mật khẩu | `employee.password_reset_requested` | SSO đặt mật khẩu tạm và bắt đổi ở lần đăng nhập sau. Không gửi mật khẩu. |
| Xoá nhân viên | **Không hỗ trợ** | Dùng `Terminated` thay cho xoá |
| Đổi `code` hoặc `username` | **Không hỗ trợ** | Liên hệ đội SSO để xử lý thủ công nếu thật sự cần |

Nên **gộp nhiều thay đổi trong cùng một lần lưu thành một sự kiện**, thay vì phát một sự kiện cho mỗi trường.

---

## 5. Kênh gửi sự kiện

PMQLNS chọn **một trong hai** phương án. Phương án A được khuyến nghị.

### 5.1 Phương án A (khuyến nghị): Transactional Outbox + RabbitMQ

**Bước 1: thêm bảng outbox vào DB của PMQLNS.** Ví dụ với SQL Server:

```sql
CREATE TABLE IdentityOutbox (
    Id           BIGINT IDENTITY PRIMARY KEY,
    EventId      UNIQUEIDENTIFIER NOT NULL UNIQUE,
    Type         VARCHAR(64)      NOT NULL,
    Payload      NVARCHAR(MAX)    NOT NULL,     -- JSON sự kiện (mục 3)
    CreatedAt    DATETIME2        NOT NULL DEFAULT SYSUTCDATETIME(),
    PublishedAt  DATETIME2        NULL
);
CREATE INDEX IX_IdentityOutbox_Unpublished ON IdentityOutbox (PublishedAt, Id);
```

**Bước 2: ghi outbox trong CÙNG transaction với dữ liệu nhân viên.**

```csharp
using var tx = await db.Database.BeginTransactionAsync();
db.Employees.Update(emp);
db.IdentityOutbox.Add(new IdentityOutbox {
    EventId = Guid.NewGuid(),
    Type    = "employee.upserted",
    Payload = JsonSerializer.Serialize(new {
        eventId = ..., type = "employee.upserted", occurredAt = DateTime.UtcNow,
        employee = ToSnapshot(emp)              // đủ các trường ở mục 2
    }, new JsonSerializerOptions(JsonSerializerDefaults.Web))
});
await db.SaveChangesAsync();
await tx.CommitAsync();                         // dữ liệu và sự kiện cùng thành công hoặc cùng thất bại
```

**Bước 3: chạy một job nền (publisher)**, chu kỳ 1–5 giây:

```text
loop:
  rows = SELECT TOP 100 * FROM IdentityOutbox WHERE PublishedAt IS NULL ORDER BY Id
  for r in rows (giữ đúng thứ tự Id):
     publish(r) lên RabbitMQ
     UPDATE IdentityOutbox SET PublishedAt = now WHERE Id = r.Id
  nếu lỗi kết nối: dừng vòng, chờ 5s rồi thử lại (các dòng chưa gửi vẫn nằm trong bảng)
```

Mã tham khảo: `OutboxPublisher` trong [src/Hrm/Program.cs](../src/Hrm/Program.cs).

**Thông số RabbitMQ:**

| Thông số | Giá trị |
|---|---|
| Host / Port | do đội SSO cung cấp (production nên dùng AMQPS cổng 5671) |
| User / Password | tài khoản riêng cho PMQLNS, chỉ có quyền **write** vào exchange `hrm.events` |
| Exchange | `hrm.events`, kiểu `fanout`, `durable = true`. PMQLNS khai báo nếu chưa có. |
| Routing key | để trống |
| Body | JSON sự kiện (mục 3), UTF-8 |
| Thuộc tính message | `delivery_mode = 2` (persistent), `message_id = eventId`, `type = type`, `content_type = application/json` |
| Publisher confirms | **nên bật** trên production. Chỉ ghi `PublishedAt` sau khi broker xác nhận. |

> PMQLNS **không** cần tạo queue. IMS tự tạo queue `ims.employee-events` và bind vào exchange.

**Vì sao phải dùng outbox, không publish ngay khi lưu:**

| Cách làm | Rủi ro |
|---|---|
| Lưu DB rồi publish | Publish lỗi thì SSO **không bao giờ** biết nhân viên đã thay đổi |
| Publish rồi lưu DB | Lưu DB lỗi thì SSO nhận thay đổi **không có thật** |
| **Outbox** | Sự kiện chỉ tồn tại khi dữ liệu đã lưu, và không mất vì nằm trong DB. Tối đa chỉ bị gửi trùng, mà IMS đã chống trùng theo `eventId`. |

### 5.2 Phương án B: gửi qua HTTP

Dùng khi PMQLNS không kết nối được RabbitMQ. **Vẫn nên dùng bảng outbox** như mục 5.1; chỉ thay bước publish bằng một lời gọi HTTP.

```http
POST {IMS_BASE}/api/hrm/events
Content-Type: application/json
X-Api-Key: <khoá do đội SSO cấp>

{ "eventId": "...", "type": "employee.upserted", "occurredAt": "...", "employee": { ... } }
```

| Mã phản hồi | Ý nghĩa | PMQLNS làm gì |
|---|---|---|
| `202` + `{"duplicate": false}` | Đã nhận, IMS sẽ xử lý | Ghi `PublishedAt` |
| `202` + `{"duplicate": true}` | Sự kiện đã nhận trước đó | Ghi `PublishedAt` (coi như thành công) |
| `400` + `{"error": "..."}` | Sai hợp đồng dữ liệu | **Không** gửi lại. Ghi log lỗi và sửa dữ liệu. |
| `401` | Sai API key | Kiểm tra cấu hình |
| `5xx`, timeout, lỗi mạng | IMS tạm thời lỗi | Gửi lại **với cùng `eventId`**, chờ tăng dần (5s, 30s, 2 phút…) |

Ví dụ với môi trường demo:

```bash
curl -X POST http://localhost:5200/api/hrm/events \
  -H 'Content-Type: application/json' -H 'X-Api-Key: pmqlns-ingest-key' \
  -d '{"eventId":"7b0f...","type":"employee.upserted","occurredAt":"2026-12-15T02:00:00Z",
       "employee":{"code":"NV900","username":"dung.pham","firstName":"Dũng","lastName":"Phạm",
       "email":"dung.pham@demo.local","phone":"0901000900","departmentCode":"KNGOAI",
       "departmentName":"Khoa Ngoại","titleCode":"DD","titleName":"Điều dưỡng",
       "allowedApps":["HIS"],"status":"Active"}}'
```

---

## 6. API đối soát mà PMQLNS cần cung cấp

IMS gọi API này **định kỳ** (khuyến nghị 1 lần mỗi đêm) và **khi đồng bộ lần đầu**, để lấy toàn bộ nhân viên và sửa mọi chỗ lệch. Đây là lưới an toàn khi có sự kiện bị mất hoặc ai đó sửa tay trên hệ thống đích.

```http
GET {PMQLNS_BASE}/api/employees?page=1&pageSize=500
Authorization: Bearer <token do PMQLNS cấp cho IMS>
```

Phản hồi:

```json
{
  "page": 1, "pageSize": 500, "total": 1234,
  "items": [ { ...employee như mục 2... }, ... ]
}
```

- Phải trả về **cả** nhân viên `Terminated` để IMS khoá đúng các tài khoản.
- Bản demo trả về một mảng không phân trang (`GET /api/employees`). Bản thật nên phân trang nếu có trên 1.000 nhân viên.
- Có thể hỗ trợ thêm `?updatedSince=<ISO 8601>` để đối soát từng phần.

---

## 7. Bảo mật

- Production bắt buộc dùng HTTPS cho HTTP và AMQPS cho RabbitMQ.
- Mỗi hệ thống dùng tài khoản và khoá riêng, quyền tối thiểu (PMQLNS chỉ được ghi vào `hrm.events` hoặc gọi `/api/hrm/events`).
- Bảng outbox chứa dữ liệu cá nhân (email, SĐT). Cần áp dụng chính sách lưu trữ, ví dụ xoá các dòng đã gửi sau 30 ngày.
- Lưu API key và mật khẩu RabbitMQ trong vault hoặc secret store, không hard-code. Phải có quy trình đổi khoá.
- Tuyệt đối **không** đưa mật khẩu người dùng vào sự kiện.

---

## 8. Checklist nghiệm thu (chạy trên môi trường demo hoặc staging)

| # | Kịch bản | Kết quả mong đợi |
|---|---|---|
| 1 | Thêm NV có `allowedApps = ["HIS"]` | User xuất hiện trên SSO với đủ attribute. HIS có tài khoản. LIS **không** có (job LIS `Skipped`). |
| 2 | Đăng nhập SSO lần đầu | Keycloak bắt đổi mật khẩu tạm |
| 3 | Sửa SĐT, mã/tên phòng ban, mã/tên chức danh | Thông tin mới có trên SSO và HIS trong vài giây |
| 4 | Thêm `LIS` vào `allowedApps` | LIS tạo tài khoản |
| 5 | Bỏ `LIS` khỏi `allowedApps` | Tài khoản LIS bị khoá. Đăng nhập LIS báo "không có quyền". |
| 6 | Cho nghỉ việc | SSO khoá user, các phiên bị huỷ. Mọi ứng dụng khoá tài khoản. |
| 7 | Nhận lại nhân viên | SSO mở lại. Các ứng dụng trong `allowedApps` mở lại. |
| 8 | Reset mật khẩu | Đăng nhập bằng mật khẩu tạm được, rồi bị bắt đổi |
| 9 | Tắt kết nối tới RabbitMQ hoặc IMS rồi sửa nhân viên | Dòng outbox ở trạng thái chưa gửi. Bật lại thì tự gửi bù. |
| 10 | Gửi lại một sự kiện cũ (cùng `eventId`) | IMS báo `duplicate`, không tạo job mới |
| 11 | Gửi sai dữ liệu (email sai, `status` lạ) | HTTP trả `400`; với RabbitMQ thì message bị loại và có log lỗi |
| 12 | Gọi API đối soát | Trả đủ nhân viên, kể cả người đã nghỉ việc |

Theo dõi kết quả trên dashboard IMS (demo: http://localhost:5200): mỗi nhân viên có một job cho mỗi đích (Keycloak / HIS / LIS) kèm trạng thái và lỗi.

---

## 9. Câu hỏi thường gặp

**Hỏi: PMQLNS đã có sẵn hàng nghìn nhân viên thì đồng bộ lần đầu thế nào?**
Đáp: Cung cấp API đối soát (mục 6), rồi đội SSO bấm "Đối soát toàn bộ" trên IMS. Không cần phát sự kiện cho từng người.

**Hỏi: Nhân viên đang có tài khoản sẵn trên SSO hoặc ứng dụng thì sao?**
Đáp: IMS tìm theo `hr_code`, sau đó theo `username`, và **nhận lại** tài khoản cũ thay vì tạo trùng. Vì vậy `username` trên PMQLNS phải trùng với username đang dùng.

**Hỏi: Muốn nhân viên tự đổi mật khẩu thì làm ở đâu?**
Đáp: Trên trang tài khoản của SSO (`{SSO_BASE}/realms/{realm}/account`). PMQLNS có thể đặt một đường link tới trang đó.

**Hỏi: Sự kiện có cần gửi theo đúng thứ tự không?**
Đáp: Publisher gửi theo thứ tự `Id` của outbox là đủ. IMS giữ thứ tự xử lý cho từng nhân viên và chỉ áp dụng bản mới nhất.

**Hỏi: Sửa một trường thì có cần gửi đủ cả ảnh chụp không?**
Đáp: **Có.** Luôn gửi đầy đủ. Thiếu trường nào thì IMS hiểu là trường đó rỗng.
