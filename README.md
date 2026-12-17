# SmartGlove

Găng tay thông minh nhận dạng cử chỉ để điều khiển thiết bị trong nhà (đèn LED, quạt, servo) bằng cảm biến gia tốc MPU6050, ESP32, MQTT và mô hình học máy.

Đồ án cuối kỳ môn *Lập trình Hệ thống nhúng và mạng kết nối vạn vật* (71ITNW30403, lớp 261_71ITNW30403_01) – Khoa CNTT, Trường Đại học Văn Lang.
Nhóm 4 – Delta. GVHD: TS. Nguyễn Trương Khang.

| Thành viên | Vai trò chính |
|---|---|
| Nguyễn Hưng Đạt (nhóm trưởng) | Xử lý dữ liệu, dashboard |
| Nguyễn Trần Huy Hoài | Nút nhà, học máy |
| Trương Anh Phú | Học máy, phần cứng |
| Trần Nam Giang | Báo cáo, poster, video |
| Đặng Tấn Phát | Báo cáo, poster, video |

Video demo: xem trong báo cáo (Phụ lục D).

## Cách hoạt động

```
Găng (ESP32 + MPU6050) --MQTT--> Laptop (Mosquitto + realtime.py + SVM + dashboard) --MQTT--> Nút nhà (ESP32: LED, rơ-le + quạt, servo)
                                                                     <----------- ack -----------
```

1. Găng đọc MPU6050 ở 50 Hz, gom 10 mẫu mỗi gói (200 ms) và gửi qua MQTT.
2. `realtime.py` trên laptop cắt cửa sổ 1 giây (bước 0,25 giây), căn hướng đeo bằng vector trọng lực, trích 33 đặc trưng và nhận dạng bằng SVM.
3. Khi cử chỉ đủ điều kiện (xác suất ≥ 0,9, 3 cửa sổ liên tiếp, hết thời gian nghỉ, găng đang mở khóa và online) thì gửi lệnh tới nút nhà.
4. Nút nhà thực hiện lệnh và gửi lại xác nhận (ack). Dashboard Streamlit hiển thị dự đoán, đồ thị gia tốc và bảng ack.

Ba cử chỉ: vẫy phải, vẫy trái, giơ tay (cộng lớp `none` là không cử chỉ). Nút nhấn trên găng dùng để khóa/mở khóa, mặc định găng khóa khi bật nguồn.

## MQTT topic

| Topic | Hướng | QoS |
|---|---|---|
| `smartglove/glove/data` | găng → laptop | 0 |
| `smartglove/glove/status` (retain, LWT) | găng → laptop | 1 |
| `smartglove/home/cmd` | laptop → nút nhà | 1 |
| `smartglove/home/ack` | nút nhà → laptop | 1 |
| `smartglove/home/status` (retain, LWT) | nút nhà → laptop | 1 |

Lệnh: `{"device": "led|fan|servo", "state": "ON|OFF|TOGGLE|OPEN|CLOSE", "id": 1}`

## Phần cứng

- 2 × ESP32 DevKit 38 chân chạy MicroPython.
- MPU6050 nối I2C (SDA = GPIO21, SCL = GPIO22), nút khóa GPIO4.
- Nút nhà: LED, module rơ-le 5 V (điều khiển quạt 5 V, nguồn riêng), servo SG90.
- Chỉ dùng điện áp thấp (≤ 5 V). Không dùng rơ-le để đóng ngắt điện lưới 220 V.

## Cài đặt và chạy (Windows)

1. Cài Python 3, Mosquitto và Thonny.
2. Cài thư viện: `py -m pip install numpy scikit-learn joblib paho-mqtt streamlit python-dotenv matplotlib`
3. **Cấu hình (không đưa lên GitHub):** sao chép `config.example.py` thành `config.py` trên mỗi ESP32, điền Wi-Fi và IP của laptop (broker). Trên laptop tạo `config.py` và `.env` tương ứng.
4. Dùng Thonny chép `main.py` và `config.py` vào từng ESP32.
5. Bật Mosquitto, rồi chạy trên laptop:
   - `py realtime.py` (nhận dạng và phát lệnh; giữ găng yên khoảng 1,5 giây để hiệu chỉnh, bấm nút để mở khóa)
   - `py -m streamlit run dashboard.py`
   - `py live_plot.py` (tùy chọn)
6. Thu dữ liệu và huấn luyện lại (tùy chọn): `py collect_data.py --person P1 --trials 20 --manual`, sau đó `py check_data.py` và `py train.py`.

Điều khiển tay không cần cử chỉ: `py ctl.py led on`, `py ctl.py fan on`, `py ctl.py servo on`.

## Kết quả đo được

- Thử trực tiếp trên 1 người ngoài dữ liệu huấn luyện: 30/30 (3 cử chỉ × 10 lần).
- Người kiểm thử P3 (không dùng để huấn luyện): SVM Accuracy 0,76, Macro-F1 0,74; baseline if-else 0,51 và 0,49.
- Độ trễ từ gói dữ liệu cuối đến ack (114 lệnh): LED/quạt trung vị 264 ms, servo trung vị khoảng 865 ms.
- Kích hoạt nhầm khi găng mở khóa: 3,21 lần/giờ (đo 0,62 giờ).

## Hạn chế

- Dữ liệu chỉ từ 3 người; lớp `none` nhận dạng còn yếu nên phải dựa vào các lớp lọc ở thời gian thực.
- Broker chưa có xác thực và chưa bật TLS; chỉ nên chạy trong mạng nội bộ.
- Nhận dạng chạy trên laptop nên laptop hoặc Wi-Fi hỏng là hệ thống ngừng.
- Chưa kiểm thử liên tục nhiều giờ; chưa đo dòng tiêu thụ.

## Cấu trúc thư mục

Thư mục thực tế xem trong repository; các tệp chính: `main.py` (firmware găng và nút nhà), `features.py`, `baseline.py`, `train.py`, `realtime.py`, `dashboard.py`, `live_plot.py`, `ctl.py`, `mqtt_util.py`, `config.example.py`, thư mục `models/` và `logs/`.

## Lưu ý bảo mật

Không commit `config.py`, `.env`, mật khẩu Wi-Fi hay địa chỉ mạng riêng. Thêm chúng vào `.gitignore`.
