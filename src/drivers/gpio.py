"""
src/drivers/gpio.py  — [Thành viên B]
Giả lập / Kết nối tín hiệu điều khiển Arduino/PLC qua cổng Serial.
"""
import time


class GPIOHandler:
    def __init__(self, config: dict):
        self.enabled = config["industrial"]["enable_arduino"]
        self.port = config["industrial"]["port"]
        self.baudrate = config["industrial"]["baudrate"]
        self.pulse_duration = config["industrial"]["pulse_duration"]
        self.serial_conn = None

        if self.enabled:
            self._connect()

    def _connect(self):
        try:
            import serial
            self.serial_conn = serial.Serial(self.port, self.baudrate, timeout=1)
            print(f"✅ Arduino kết nối: {self.port} @ {self.baudrate} baud")
        except Exception as e:
            print(f"⚠️  Không kết nối được Arduino: {e}")
            self.serial_conn = None

    def trigger_reject(self):
        """Gửi tín hiệu 'gạt sản phẩm lỗi' (FAIL signal)."""
        if not self.enabled:
            print("🔌 [DEMO] Tín hiệu REJECT gửi (Arduino chưa bật)")
            return
        if self.serial_conn:
            self.serial_conn.write(b'1')
            time.sleep(self.pulse_duration)
            self.serial_conn.write(b'0')

    def close(self):
        if self.serial_conn:
            self.serial_conn.close()
