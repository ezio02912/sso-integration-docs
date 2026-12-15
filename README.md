# Tài liệu tích hợp SSO

Trang tài liệu: **https://ezio02912.github.io/sso-integration-docs/**

| Tài liệu | Dành cho |
|---|---|
| [Tích hợp PMQLNS](docs/TICH_HOP_PMQLNS.md) | Đội phần mềm quản lý nhân sự: hợp đồng dữ liệu, sự kiện, outbox + RabbitMQ hoặc HTTP, API đối soát |
| [Tích hợp SSO cho ứng dụng](docs/TICH_HOP_UNG_DUNG_SSO.md) | HIS, LIS và các ứng dụng khác: OIDC, claims, quy tắc bắt buộc, REST hoặc SCIM provisioning |

## Cấu trúc

```text
docs/                    nội dung Markdown (nguồn)
site/                    build.py + template/CSS/JS: chuyển Markdown thành HTML
.github/workflows/       build và deploy lên GitHub Pages mỗi khi push vào main
scripts/                 đồng bộ tài liệu từ repo nguồn
```

## Xem trước trên máy

```bash
pip install markdown==3.7 pygments==2.18.0
python site/build.py docs _site
python -m http.server -d _site 8000
```

Sau đó mở http://localhost:8000.

## Cập nhật

Bản gốc của tài liệu nằm cùng mã demo ở thư mục `demo/hrm-sso-sync/docs` của repo nguồn. Sau khi sửa ở đó, đồng bộ sang repo này:

```bash
scripts/sync-from-source.sh <đường dẫn tới demo/hrm-sso-sync/docs>
git add -A && git commit -m "Cập nhật tài liệu" && git push
```

Push vào `main` thì GitHub Actions tự build và deploy lại trang.

> Các giá trị như `Temp@123`, `his-secret`, `pmqlns-ingest-key` trong tài liệu chỉ là giá trị mẫu của môi trường demo chạy trên máy.
