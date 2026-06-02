"""
src/services/exporter.py  — [Thành viên C]
Xuất báo cáo lịch sử quét sản phẩm từ file CSV sang định dạng Excel (.xlsx) chuyên nghiệp.
Hỗ trợ ghi nhận thông tin loại khuyết tật đa lớp (Crushed, Torn, Dirty).
"""
import os
import pandas as pd
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
from openpyxl.utils import get_column_letter


class ExcelExporter:
    def __init__(self, log_csv_path: str):
        self.log_csv_path = log_csv_path

    def export(self, export_path: str) -> bool:
        """
        Đọc lịch sử từ CSV, định dạng bảng Excel chuyên nghiệp và xuất file.
        """
        try:
            if not os.path.exists(self.log_csv_path):
                print(f"⚠️ File log CSV không tồn tại tại: {self.log_csv_path}")
                return False

            # Đọc dữ liệu từ file log CSV một cách BỀN VỮNG.
            # Log có thể trộn dòng cũ (5 cột, trước khi thêm defect_type) với dòng mới (6 cột),
            # khiến pd.read_csv mặc định bị vỡ. Ta đọc thủ công và chuẩn hoá về đúng 6 cột.
            import csv as _csv
            EXPECTED_COLS = ["timestamp", "product_id", "result", "confidence", "image_path", "defect_type"]
            rows = []
            with open(self.log_csv_path, "r", newline="", encoding="utf-8") as f:
                reader = _csv.reader(f)
                next(reader, None)  # bỏ dòng header (có thể là header cũ 5 cột)
                for raw in reader:
                    if not raw or not any(field.strip() for field in raw):
                        continue
                    raw = (raw + [""] * len(EXPECTED_COLS))[:len(EXPECTED_COLS)]
                    rows.append(dict(zip(EXPECTED_COLS, raw)))
            df = pd.DataFrame(rows, columns=EXPECTED_COLS)
            df["confidence"] = pd.to_numeric(df["confidence"], errors="coerce").fillna(0.0)
            df["defect_type"] = df["defect_type"].replace("", "None").fillna("None")

            # Khởi tạo workbook mới
            wb = Workbook()
            ws = wb.active
            ws.title = "Báo Cáo Kiểm Tra"

            # Đảm bảo hiển thị lưới (grid lines)
            ws.views.sheetView[0].showGridLines = True

            # Định nghĩa các Style cao cấp
            title_font = Font(name="Segoe UI", size=16, bold=True, color="1F497D")
            subtitle_font = Font(name="Segoe UI", size=10, italic=True, color="595959")
            header_font = Font(name="Segoe UI", size=11, bold=True, color="FFFFFF")
            header_fill = PatternFill(start_color="1F497D", end_color="1F497D", fill_type="solid") # Deep navy

            data_font = Font(name="Segoe UI", size=10)
            ok_font = Font(name="Segoe UI", size=10, bold=True, color="2E7D32") # Dark green
            fail_font = Font(name="Segoe UI", size=10, bold=True, color="C62828") # Dark red

            align_center = Alignment(horizontal="center", vertical="center")
            align_left = Alignment(horizontal="left", vertical="center")
            align_right = Alignment(horizontal="right", vertical="center")

            thin_border = Border(
                left=Side(style='thin', color='D9D9D9'),
                right=Side(style='thin', color='D9D9D9'),
                top=Side(style='thin', color='D9D9D9'),
                bottom=Side(style='thin', color='D9D9D9')
            )

            # 1. Viết Tiêu đề báo cáo
            ws['A1'] = "BÁO CÁO THỐNG KÊ KIỂM TRA CHẤT LƯỢNG SẢN PHẨM"
            ws['A1'].font = title_font
            ws['A2'] = f"Hệ thống: Comvis Box AI | Thời gian xuất: {pd.Timestamp.now().strftime('%Y-%m-%d %H:%M:%S')}"
            ws['A2'].font = subtitle_font

            # 2. Tính toán và viết Khối thống kê tổng hợp (Summary Card)
            total_items = len(df)
            ok_count = len(df[df['result'] == 'OK']) if total_items > 0 else 0
            fail_count = len(df[df['result'] == 'FAIL']) if total_items > 0 else 0
            yield_rate = (ok_count / total_items * 100) if total_items > 0 else 100.0

            ws['A4'] = "Tổng sản phẩm quét:"
            ws['B4'] = total_items
            ws['A5'] = "Đạt chất lượng (OK):"
            ws['B5'] = ok_count
            ws['A6'] = "Không đạt (FAIL):"
            ws['B6'] = fail_count
            ws['A7'] = "Tỷ lệ đạt chuẩn (Yield):"
            ws['B7'] = f"{yield_rate:.2f}%"

            # Định dạng khối thống kê
            for row in range(4, 8):
                ws[f'A{row}'].font = Font(name="Segoe UI", size=10, bold=True)
                ws[f'B{row}'].font = Font(name="Segoe UI", size=10, bold=True, color="1F497D")
                ws[f'A{row}'].alignment = align_left
                ws[f'B{row}'].alignment = align_left

            # 3. Viết thanh tiêu đề cột (Headers - Hàng 9)
            headers = ["STT", "Thời gian quét", "Mã sản phẩm", "Kết quả kiểm tra", "Độ tin cậy AI", "Dạng khuyết tật (Đa lớp)", "Đường dẫn ảnh lỗi"]
            for col_idx, h_text in enumerate(headers, 1):
                cell = ws.cell(row=9, column=col_idx, value=h_text)
                cell.font = header_font
                cell.fill = header_fill
                cell.alignment = align_center
                cell.border = thin_border

            # 4. Điền dữ liệu chi tiết
            for r_idx, row_data in df.iterrows():
                ws_row = r_idx + 10
                
                # STT
                ws.cell(row=ws_row, column=1, value=r_idx + 1).font = data_font
                ws.cell(row=ws_row, column=1).alignment = align_center
                ws.cell(row=ws_row, column=1).border = thin_border
                
                # Thời gian
                ws.cell(row=ws_row, column=2, value=str(row_data['timestamp'])).font = data_font
                ws.cell(row=ws_row, column=2).alignment = align_center
                ws.cell(row=ws_row, column=2).border = thin_border
                
                # Mã sản phẩm
                ws.cell(row=ws_row, column=3, value=str(row_data['product_id'])).font = data_font
                ws.cell(row=ws_row, column=3).alignment = align_center
                ws.cell(row=ws_row, column=3).border = thin_border
                
                # Kết quả (OK/FAIL) - Tô màu có điều kiện trực tiếp
                res_cell = ws.cell(row=ws_row, column=4, value=str(row_data['result']))
                if row_data['result'] == 'OK':
                    res_cell.font = ok_font
                else:
                    res_cell.font = fail_font
                res_cell.alignment = align_center
                res_cell.border = thin_border
                
                # Độ tin cậy AI
                conf_val = float(row_data['confidence'])
                conf_cell = ws.cell(row=ws_row, column=5, value=conf_val)
                conf_cell.font = data_font
                conf_cell.number_format = '0.00%' # Hiển thị dạng %
                conf_cell.alignment = align_right
                conf_cell.border = thin_border

                # Dạng khuyết tật (Đa lớp)
                defect_val = str(row_data['defect_type']) if 'defect_type' in row_data and pd.notna(row_data['defect_type']) else "None"
                cell_defect = ws.cell(row=ws_row, column=6, value=defect_val)
                cell_defect.font = data_font
                if defect_val == "Crushed":
                    cell_defect.font = Font(name="Segoe UI", size=10, bold=True, color="E65100") # Dark orange
                elif defect_val == "Torn":
                    cell_defect.font = Font(name="Segoe UI", size=10, bold=True, color="C62828") # Dark red
                elif defect_val == "Dirty":
                    cell_defect.font = Font(name="Segoe UI", size=10, bold=True, color="FD8A07") # Yellow-orange
                cell_defect.alignment = align_center
                cell_defect.border = thin_border
                
                # Đường dẫn ảnh lỗi
                img_path = str(row_data['image_path']) if pd.notna(row_data['image_path']) else ""
                cell_img = ws.cell(row=ws_row, column=7, value=img_path)
                cell_img.font = Font(name="Segoe UI", size=9, color="595959", underline="single")
                cell_img.alignment = align_left
                cell_img.border = thin_border

            # 5. Tự động co giãn độ rộng cột dựa trên nội dung dài nhất
            for col in ws.columns:
                max_len = 0
                col_letter = get_column_letter(col[0].column)
                for cell in col:
                    if cell.row < 3: # Bỏ qua hàng tiêu đề lớn để tránh giãn cột quá rộng
                        continue
                    if cell.value:
                        max_len = max(max_len, len(str(cell.value)))
                ws.column_dimensions[col_letter].width = max(max_len + 4, 12)

            # Tạo thư mục xuất nếu chưa tồn tại
            os.makedirs(os.path.dirname(os.path.abspath(export_path)), exist_ok=True)
            wb.save(export_path)
            print(f"✅ Xuất Excel báo cáo thành công tại: {export_path}")
            return True
        except Exception as e:
            print(f"⚠️ Lỗi trong quá trình xuất Excel: {e}")
            return False
