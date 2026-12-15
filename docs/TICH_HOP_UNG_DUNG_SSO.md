# Tài liệu tích hợp SSO cho ứng dụng (HIS, LIS, EDOC199…)

| | |
|---|---|
| **Đối tượng** | Đội phát triển các phần mềm muốn đăng nhập bằng SSO |
| **Chuẩn sử dụng** | OpenID Connect 1.0 (Authorization Code + PKCE), SCIM 2.0 (tuỳ chọn) |
| **Phiên bản** | 1.0 |
| **Môi trường demo** | `demo/hrm-sso-sync`: Keycloak ở http://localhost:8180, realm `demo`. Ứng dụng mẫu: HIS (5101), LIS (5102). |

---

## 1. Tổng quan

Một ứng dụng tích hợp SSO gồm **2 phần độc lập**:

| Phần | Bắt buộc? | Nội dung |
|---|:-:|---|
| **A. Đăng nhập (OIDC)** | ✔ | Người dùng đăng nhập tại trang SSO. Ứng dụng nhận token chứa thông tin nhân viên. **Ứng dụng không giữ mật khẩu.** |
| **B. Nhận tài khoản (provisioning)** | Tuỳ chọn | IMS chủ động **tạo, sửa, khoá** tài khoản trong ứng dụng theo dữ liệu nhân sự, kể cả khi người dùng chưa đăng nhập lần nào |

```text
             ┌──────── (B) IMS đẩy tài khoản: REST riêng / SCIM 2.0 ─────────┐
             │                                                              ▼
 PMQLNS ─▶ IMS ─▶ SSO (Keycloak)  ◀── (A) OIDC: chuyển hướng đăng nhập ── Ứng dụng của bạn
```

Dữ liệu nhân viên (họ tên, phòng ban, chức danh, SĐT, quyền dùng ứng dụng) **đến từ PMQLNS**. Ứng dụng chỉ đọc, không sửa ngược.

---

## 2. Đăng ký ứng dụng với đội SSO

### 2.1 Thông tin ứng dụng cần gửi

| Thông tin | Ví dụ | Ghi chú |
|---|---|---|
| **Mã ứng dụng** (đề xuất) | `EDOC199` | Chữ HOA, không dấu, không khoảng trắng. Chính là giá trị trong claim `allowed_apps` và trong danh mục ứng dụng của PMQLNS. |
| Tên hiển thị | Quản lý văn bản điện tử | |
| Loại ứng dụng | Web có backend / SPA / Mobile / Desktop | Quyết định dùng client confidential hay public |
| Redirect URI | `https://edoc.benhvien.vn/signin-oidc` | Phải khớp **chính xác**; có thể khai báo nhiều URI |
| Post-logout redirect URI | `https://edoc.benhvien.vn/` | |
| Back-channel logout URL | `https://edoc.benhvien.vn/backchannel-logout` | Khuyến nghị (mục 4, R5) |
| Kiểu nhận tài khoản | `none` / `rest` / `scim` | Xem mục 6 |
| Endpoint nhận tài khoản | `https://edoc.benhvien.vn/scim/v2` | Bỏ qua nếu kiểu là `none` |

### 2.2 Đội SSO trả lại

| Thông tin | Ví dụ (demo) |
|---|---|
| `client_id` | `his-app` |
| `client_secret` | `his-secret`, chỉ có với client confidential. **Lưu trong secret store.** |
| Issuer | `http://localhost:8180/realms/demo` (production: `https://sso.<domain>/realms/<realm>`) |
| Discovery URL | `{issuer}/.well-known/openid-configuration` |
| Token để nhận tài khoản | Bearer token mà IMS sẽ gửi kèm khi gọi API của ứng dụng (mục 6) |
| Mã ứng dụng chính thức | `HIS`, `LIS`, `EDOC199`… |

Trên SSO, đội SSO sẽ tạo client, cấu hình mapper cho các claim ở mục 3.3, và thêm connector trên IMS nếu ứng dụng nhận tài khoản.

---

## 3. Phần A: Đăng nhập bằng OpenID Connect

### 3.1 Các endpoint

Lấy tự động từ Discovery URL, **không nên hard-code**:

| Endpoint | Đường dẫn (sau `{issuer}`) |
|---|---|
| Authorization | `/protocol/openid-connect/auth` |
| Token | `/protocol/openid-connect/token` |
| UserInfo | `/protocol/openid-connect/userinfo` |
| JWKS (khoá ký) | `/protocol/openid-connect/certs` |
| End session (đăng xuất) | `/protocol/openid-connect/logout` |

### 3.2 Luồng đăng nhập

Luồng duy nhất được phép là **Authorization Code + PKCE (S256)**.

| Loại ứng dụng | Kiểu client |
|---|---|
| Web có backend (ASP.NET, Spring, Laravel…) | Confidential: có `client_secret` và PKCE |
| SPA (React, Angular…) | Public: chỉ dùng PKCE, không có secret |
| Mobile hoặc Desktop | Public: PKCE + redirect qua custom scheme hoặc loopback |

Hai luồng sau bị **cấm**: Implicit, và Resource Owner Password (ứng dụng tự nhận username/password rồi gửi cho SSO).

```text
1. Người dùng mở ứng dụng → bấm "Đăng nhập"
2. Ứng dụng chuyển hướng sang {issuer}/protocol/openid-connect/auth
     ?client_id=...&response_type=code&scope=openid profile email
     &redirect_uri=...&state=...&nonce=...&code_challenge=...&code_challenge_method=S256
3. Người dùng đăng nhập TRÊN TRANG SSO (đã có phiên SSO thì bỏ qua bước này)
4. SSO chuyển về redirect_uri?code=...&state=...
5. Backend của ứng dụng gọi Token endpoint (từ server) để đổi code lấy id_token, access_token, refresh_token
6. Ứng dụng kiểm tra token và thực hiện các quy tắc ở mục 4, rồi tạo phiên đăng nhập của riêng mình
```

Scope cần xin: `openid profile email`. Các claim nghiệp vụ ở mục 3.3 được SSO tự thêm vào token cho client của bạn.

### 3.3 Các claim trong token

| Claim | Ví dụ | Nguồn / Ý nghĩa |
|---|---|---|
| `sub` | `bd459a00-838a-…` | ID của user trên SSO, cố định |
| `preferred_username` | `an.nguyen` | Tên đăng nhập |
| `name`, `given_name`, `family_name` | `An Nguyễn Văn`, `An`, `Nguyễn Văn` | Họ tên |
| `email` | `an.nguyen@benhvien.vn` | |
| `phone_number` | `0901000001` | SĐT |
| **`hr_code`** | `NV001` | **Mã nhân viên trên PMQLNS. Dùng làm khoá liên kết với tài khoản trong ứng dụng.** |
| `department_code` / `department_name` | `KNOI` / `Khoa Nội` | Phòng ban |
| `title_code` / `title_name` | `BS` / `Bác sĩ` | Chức danh |
| **`allowed_apps`** | `["HIS","LIS"]` | **Mã các ứng dụng nhân viên được phép dùng.** Luôn là mảng. |

Ví dụ phần payload của ID token:

```json
{
  "iss": "http://localhost:8180/realms/demo",
  "aud": "his-app",
  "sub": "bd459a00-838a-4f48-aeb9-f3a36c7bb6eb",
  "preferred_username": "an.nguyen",
  "name": "An Nguyễn Văn",
  "email": "an.nguyen@demo.local",
  "phone_number": "0901000001",
  "hr_code": "NV001",
  "department_code": "KNOI",
  "department_name": "Khoa Nội",
  "title_code": "BS",
  "title_name": "Bác sĩ",
  "allowed_apps": ["HIS", "LIS"]
}
```

---

## 4. Quy tắc BẮT BUỘC

| # | Quy tắc | Chi tiết |
|---|---|---|
| **R1** | **Kiểm tra token** | Kiểm tra chữ ký bằng JWKS, `iss` đúng issuer, `aud`/`azp` đúng `client_id` của bạn, `exp` chưa hết hạn, `nonce` khớp. Nên dùng thư viện OIDC có sẵn, không tự viết. |
| **R2** | **Kiểm tra quyền vào ứng dụng** | Nếu `allowed_apps` **không chứa mã ứng dụng của bạn**, **không** tạo phiên đăng nhập: trả về trang 403 "Không có quyền truy cập". Một tài khoản SSO hợp lệ **chưa đủ** để vào mọi ứng dụng. |
| **R3** | **Liên kết người dùng bằng `hr_code`** (hoặc `sub`) | Không dùng email hay họ tên để tìm tài khoản, vì các giá trị đó có thể thay đổi. |
| **R4** | **Không giữ mật khẩu** | Bỏ form đăng nhập bằng mật khẩu riêng. Nếu cần một tài khoản quản trị khẩn cấp thì chỉ dùng nội bộ, có ghi log, và không cấp cho nhân viên. |
| **R5** | **Đăng xuất đúng cách** | Gọi `end_session_endpoint` kèm `id_token_hint` và `post_logout_redirect_uri` (đăng xuất khỏi SSO, không chỉ xoá cookie của ứng dụng). **Khuyến nghị** hỗ trợ back-channel logout để SSO huỷ được phiên ở ứng dụng khi nhân viên nghỉ việc. |
| **R6** | **Phân quyền theo mã, không theo tên** | Dùng `title_code` và `department_code` để quyết định quyền trong ứng dụng, thông qua bảng ánh xạ mã → vai trò do ứng dụng tự quản lý. Không dùng `title_name`. |
| **R7** | **Thời hạn phiên đăng nhập** | Phiên của ứng dụng không nên dài hơn 8–10 giờ. Khi làm mới token hoặc mở lại ứng dụng, phải kiểm tra lại R2. Nếu dùng provisioning (mục 6), kiểm tra thêm `active` của tài khoản cục bộ ở mỗi request quan trọng. |
| **R8** | **Chỉ dùng HTTPS trên production** | Redirect URI phải là `https://` (trừ `localhost` khi phát triển). Đồng bộ giờ máy chủ bằng NTP, vì lệch giờ sẽ làm token bị từ chối. |

---

## 5. Code mẫu

### 5.1 ASP.NET Core (.NET 8+)

Bản đầy đủ: [src/DemoApp/Program.cs](../src/DemoApp/Program.cs).

```csharp
builder.Services.AddAuthentication(o =>
    {
        o.DefaultScheme = CookieAuthenticationDefaults.AuthenticationScheme;
        o.DefaultChallengeScheme = OpenIdConnectDefaults.AuthenticationScheme;
    })
    .AddCookie(o => { o.Cookie.Name = "EDOC.auth"; o.ExpireTimeSpan = TimeSpan.FromHours(8); })
    .AddOpenIdConnect(o =>
    {
        o.Authority = "https://sso.benhvien.vn/realms/benhvien";
        o.ClientId = "edoc-app";
        o.ClientSecret = builder.Configuration["Oidc:ClientSecret"];
        o.ResponseType = "code";
        o.UsePkce = true;
        o.SaveTokens = true;                 // cần id_token để đăng xuất SSO
        o.MapInboundClaims = false;          // giữ nguyên tên claim: hr_code, allowed_apps…
        o.Scope.Add("email");
        o.TokenValidationParameters.NameClaimType = "preferred_username";

        // R2: kiểm tra quyền vào ứng dụng
        o.Events.OnTokenValidated = ctx =>
        {
            var apps = ctx.Principal!.FindAll("allowed_apps").Select(c => c.Value);
            if (!apps.Contains("EDOC199", StringComparer.OrdinalIgnoreCase))
            {
                ctx.HandleResponse();
                ctx.Response.Redirect("/denied");
            }
            return Task.CompletedTask;
        };
    });

// R5: đăng xuất cả ứng dụng lẫn SSO
app.MapGet("/logout", () => Results.SignOut(new() { RedirectUri = "/" },
    [CookieAuthenticationDefaults.AuthenticationScheme, OpenIdConnectDefaults.AuthenticationScheme]));
```

### 5.2 Java Spring Boot 3 (spring-boot-starter-oauth2-client)

```yaml
spring:
  security:
    oauth2:
      client:
        registration:
          sso:
            client-id: edoc-app
            client-secret: ${OIDC_CLIENT_SECRET}
            authorization-grant-type: authorization_code
            scope: openid,profile,email
            redirect-uri: "{baseUrl}/login/oauth2/code/sso"
        provider:
          sso:
            issuer-uri: https://sso.benhvien.vn/realms/benhvien
            user-name-attribute: preferred_username
```

```java
@Bean
SecurityFilterChain security(HttpSecurity http, ClientRegistrationRepository repo) throws Exception {
    var logout = new OidcClientInitiatedLogoutSuccessHandler(repo);   // R5
    logout.setPostLogoutRedirectUri("{baseUrl}/");
    http.authorizeHttpRequests(a -> a.requestMatchers("/denied").permitAll().anyRequest().authenticated())
        .oauth2Login(o -> o.userInfoEndpoint(u -> u.oidcUserService(appAccessCheck())))
        .logout(l -> l.logoutSuccessHandler(logout));
    return http.build();
}

// R2: chặn người dùng không có mã ứng dụng trong allowed_apps
OAuth2UserService<OidcUserRequest, OidcUser> appAccessCheck() {
    var delegate = new OidcUserService();
    return req -> {
        OidcUser user = delegate.loadUser(req);
        List<String> apps = user.getClaimAsStringList("allowed_apps");
        if (apps == null || !apps.contains("EDOC199"))
            throw new OAuth2AuthenticationException(new OAuth2Error("access_denied", "Không có quyền dùng EDOC199", null));
        return user;
    };
}
```

### 5.3 SPA (React, Angular, Vue)

- Dùng thư viện `oidc-client-ts`, hoặc `keycloak-js`, với client **public** và PKCE.
- `allowed_apps` cũng phải được kiểm tra ở **backend API**: API kiểm tra access token (`iss`, `aud`, chữ ký) và claim `allowed_apps`. Không chỉ ẩn giao diện ở frontend.
- Lưu token trong bộ nhớ, không lưu vào `localStorage`.

### 5.4 Ngôn ngữ khác

Dùng thư viện đã được chứng nhận OpenID: PHP `jumbojett/openid-connect-php`, Node.js `openid-client`, Python `authlib`, Go `coreos/go-oidc`. Áp dụng đủ quy tắc R1–R8.

---

## 6. Phần B: Nhận tài khoản từ IMS (provisioning)

Chọn **một trong 3 mức**:

| Mức | Cách làm | Khi nào dùng |
|---|---|---|
| **0: Tự tạo khi đăng nhập (JIT)** | Không cần API. Lần đăng nhập đầu, ứng dụng tự tạo tài khoản cục bộ từ các claim. Mỗi lần đăng nhập thì cập nhật lại. | Ứng dụng đơn giản, không cần chuẩn bị quyền trước |
| **1: REST API riêng** | Ứng dụng cung cấp 1 API `PUT` theo đặc tả mục 6.2 | Ứng dụng tự viết, muốn API đơn giản |
| **2: SCIM 2.0** | Ứng dụng cung cấp các endpoint SCIM tối thiểu (mục 6.3) | Ứng dụng đã hỗ trợ SCIM, hoặc muốn theo chuẩn quốc tế |

Mức 0 có nhược điểm: không khoá được tài khoản của người **chưa đăng nhập lại**, và không chuẩn bị được quyền trước khi người dùng vào lần đầu. Với HIS, LIS và các hệ thống có dữ liệu bệnh nhân, nên dùng **mức 1 hoặc 2**.

### 6.1 Quy tắc chung cho mức 1 và mức 2

- IMS **chỉ tạo** tài khoản khi mã ứng dụng có trong `allowedApps` của nhân viên.
- Khi nhân viên nghỉ việc **hoặc** bị thu hồi quyền dùng ứng dụng, IMS gửi `active = false`. Ứng dụng phải **khoá** tài khoản, **huỷ các phiên đang mở**, và **không xoá dữ liệu**.
- Mọi lời gọi đều **idempotent**: gọi lại cùng dữ liệu không tạo bản trùng.
- IMS tự thử lại khi gặp `5xx` hoặc timeout (chờ tăng dần tới 60 giây, tối đa 10 lần). Trả `4xx` nghĩa là dữ liệu sai: IMS ghi lỗi trên dashboard và không thử lại vô hạn.
- Xác thực bằng header `Authorization: Bearer <token>`, token do hai bên thống nhất. Production bắt buộc dùng HTTPS. Có thể giới hạn chỉ nhận request từ IP của IMS.
- Thời gian phản hồi nên dưới 5 giây.

### 6.2 Mức 1: REST API riêng

```http
PUT {APP_BASE}/api/provisioning/users/{hrCode}
Authorization: Bearer <provisioning-token>
Content-Type: application/json
```

Body:

| Trường | Kiểu | Ghi chú |
|---|---|---|
| `username` | string | Tên đăng nhập SSO, không đổi |
| `firstName`, `lastName`, `fullName` | string | |
| `email` | string | |
| `phone` | string \| null | |
| `departmentCode`, `departmentName` | string \| null | |
| `titleCode`, `titleName` | string \| null | |
| `active` | bool | `false` nghĩa là khoá tài khoản (nghỉ việc hoặc bị thu hồi quyền dùng ứng dụng) |

```json
{
  "username": "an.nguyen", "firstName": "An", "lastName": "Nguyễn Văn", "fullName": "Nguyễn Văn An",
  "email": "an.nguyen@benhvien.vn", "phone": "0901000001",
  "departmentCode": "KNOI", "departmentName": "Khoa Nội",
  "titleCode": "BS", "titleName": "Bác sĩ",
  "active": true
}
```

| Phản hồi | Ý nghĩa |
|---|---|
| `200 OK` + `{"id": "<ID tài khoản trong ứng dụng>"}` | Đã tạo hoặc cập nhật (dùng chung một mã) |
| `400` | Dữ liệu sai, kèm `{"error": "..."}` |
| `401` / `403` | Sai token |
| `409` | Xung đột không tự xử lý được, ví dụ `username` đã thuộc về một `hrCode` khác |
| `5xx` | Lỗi tạm thời, IMS sẽ thử lại |

Logic gợi ý ở phía ứng dụng:

```text
acc = tìm tài khoản theo hrCode
nếu không có: tạo mới (gán vai trò mặc định theo titleCode/departmentCode)
cập nhật các trường; nếu active = false: khoá tài khoản + huỷ phiên đăng nhập
trả về { id: acc.id }
```

### 6.3 Mức 2: SCIM 2.0 (RFC 7643 / 7644)

**Các endpoint tối thiểu:**

| Method | Đường dẫn | Mục đích |
|---|---|---|
| `GET` | `/Users?filter=externalId eq "NV001"` | Tìm theo mã nhân viên. Trả `ListResponse`, có thể rỗng. |
| `GET` | `/Users/{id}` | Đọc một user (`404` nếu không có) |
| `POST` | `/Users` | Tạo mới, trả `201` kèm user có `id` |
| `PUT` | `/Users/{id}` | Thay thế toàn bộ, trả `200` kèm user |

- Content-Type `application/scim+json`. Tên thuộc tính **phân biệt hoa thường**: `Resources`, `totalResults`…
- Ứng dụng có thể hỗ trợ thêm `PATCH` và `DELETE`, nhưng IMS **không dùng** (IMS khoá bằng `active = false`).

**Ánh xạ thuộc tính:**

| SCIM | Dữ liệu nhân sự |
|---|---|
| `externalId` | `hr_code`, mã nhân viên. **Dùng làm khoá liên kết.** |
| `userName` | `username` |
| `name.givenName` / `name.familyName` / `name.formatted` | Tên / Họ và tên đệm / Họ tên đầy đủ |
| `displayName` | Họ tên đầy đủ |
| `emails[0].value` (`type: work`, `primary: true`) | email |
| `phoneNumbers[0].value` (`type: work`) | SĐT |
| `title` | Tên chức danh |
| `active` | Có được dùng ứng dụng hay không |
| `urn:ietf:params:scim:schemas:extension:enterprise:2.0:User` → `employeeNumber`, `department` | Mã nhân viên, tên phòng ban |
| `urn:axis:params:scim:schemas:extension:hrm:1.0:User` → `departmentCode`, `titleCode` | Mã phòng ban, mã chức danh (SCIM chuẩn không có) |

**Ví dụ request do IMS gửi:**

```json
{
  "schemas": [
    "urn:ietf:params:scim:schemas:core:2.0:User",
    "urn:ietf:params:scim:schemas:extension:enterprise:2.0:User",
    "urn:axis:params:scim:schemas:extension:hrm:1.0:User"
  ],
  "externalId": "NV002",
  "userName": "binh.tran",
  "name": { "givenName": "Bình", "familyName": "Trần Thị", "formatted": "Trần Thị Bình" },
  "displayName": "Trần Thị Bình",
  "title": "Kỹ thuật viên",
  "active": true,
  "emails": [ { "value": "binh.tran@benhvien.vn", "type": "work", "primary": true } ],
  "phoneNumbers": [ { "value": "0901000002", "type": "work" } ],
  "urn:ietf:params:scim:schemas:extension:enterprise:2.0:User": { "employeeNumber": "NV002", "department": "Khoa Xét nghiệm" },
  "urn:axis:params:scim:schemas:extension:hrm:1.0:User": { "departmentCode": "KXN", "titleCode": "KTV" }
}
```

Bản cài đặt mẫu: nhánh `scim` trong [src/DemoApp/Program.cs](../src/DemoApp/Program.cs).

### 6.4 Thử nhanh với môi trường demo

```bash
# REST (HIS)
curl -X PUT http://localhost:5101/api/provisioning/users/NV777 \
  -H 'Authorization: Bearer his-provisioning-token' -H 'Content-Type: application/json' \
  -d '{"username":"test.user","fullName":"Test User","email":"t@demo.local","titleCode":"BS","titleName":"Bác sĩ","active":true}'
```

```bash
# SCIM (LIS)
curl 'http://localhost:5102/scim/v2/Users?filter=externalId%20eq%20%22NV002%22' -H 'Authorization: Bearer lis-scim-token'
```

---

## 7. Checklist nghiệm thu

| # | Kịch bản | Kết quả mong đợi |
|---|---|---|
| 1 | Bấm Đăng nhập | Chuyển sang trang SSO, đăng nhập xong quay về ứng dụng |
| 2 | Đã đăng nhập ở ứng dụng khác, rồi mở ứng dụng này | Vào thẳng, **không** hỏi mật khẩu |
| 3 | Người dùng **không** có mã ứng dụng trong `allowed_apps` | Trang 403, không tạo phiên |
| 4 | Các claim `hr_code`, `department_code`, `title_code`… | Hiển thị và phân quyền đúng |
| 5 | Đăng xuất | Mất phiên ở ứng dụng **và** SSO. Mở lại phải đăng nhập lại. |
| 6 | Nhân viên nghỉ việc (bấm trên PMQLNS) | Tài khoản trong ứng dụng bị khoá trong vài giây. Phiên đang mở bị huỷ (nếu có back-channel logout) hoặc bị chặn ở request tiếp theo. |
| 7 | Thu hồi mã ứng dụng khỏi `allowedApps` | Như kịch bản 6, nhưng các ứng dụng khác vẫn dùng bình thường |
| 8 | Đổi phòng ban hoặc chức danh trên PMQLNS | Tài khoản trong ứng dụng cập nhật, vai trò thay đổi theo bảng ánh xạ mã |
| 9 | Ứng dụng tạm dừng 5 phút rồi chạy lại | Các thay đổi trong lúc dừng được IMS gửi bù (dashboard IMS: `Retrying` rồi `Succeeded`) |
| 10 | Gọi API provisioning 2 lần với cùng dữ liệu | Không tạo tài khoản trùng |

---

## 8. Xử lý sự cố

| Hiện tượng | Nguyên nhân thường gặp | Cách xử lý |
|---|---|---|
| SSO báo `Invalid parameter: redirect_uri` | Redirect URI không khớp với URI đã đăng ký | Gửi đội SSO chính xác URI, kể cả `http`/`https`, cổng, và dấu `/` cuối |
| `IDX10205: Issuer validation failed` | Issuer trong token khác `Authority` mà ứng dụng cấu hình (thường do gọi SSO qua tên miền nội bộ) | Dùng đúng issuer công khai mà đội SSO cung cấp |
| Đăng nhập xong quay lại vẫn báo lỗi `Correlation failed` | Cookie `SameSite` bị trình duyệt chặn khi chạy HTTP | Production chạy HTTPS. Môi trường dev: `ResponseMode = query` và `SameSite = Lax` (như ứng dụng mẫu). |
| Token thiếu `hr_code` hoặc `allowed_apps` | Client chưa có mapper, hoặc ứng dụng đổi tên claim | Báo đội SSO thêm mapper. .NET: đặt `MapInboundClaims = false`. |
| Luôn bị 403 dù đã được cấp quyền trên PMQLNS | Mã ứng dụng khác chữ hoa/thường, hoặc token cũ | So sánh không phân biệt hoa thường. Đăng xuất rồi đăng nhập lại để lấy token mới. |
| Token bị từ chối vì `exp` hoặc `nbf` | Giờ máy chủ bị lệch | Bật đồng bộ NTP |
| Không nhận được tài khoản từ IMS | Sai token, sai URL, hoặc ứng dụng trả `4xx` | Xem cột "Lỗi gần nhất" trên dashboard IMS |

Liên hệ đội SSO/IMS để được cấp client, mã ứng dụng, token, và quyền xem dashboard.
