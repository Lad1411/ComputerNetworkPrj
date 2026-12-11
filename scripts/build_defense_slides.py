"""Build Duc's three editable 16:9 theory slides (python-pptx required).

Run from the repository root: python scripts/build_defense_slides.py
PDF/PNG exports are produced by PowerPoint from the saved PPTX.
"""
from pathlib import Path
import csv
import statistics

from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_SHAPE, MSO_CONNECTOR
from pptx.enum.text import PP_ALIGN, MSO_ANCHOR
from pptx.util import Inches, Pt

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / 'docs' / 'slides'
OUT.mkdir(parents=True, exist_ok=True)
prs = Presentation()
prs.slide_width, prs.slide_height = Inches(13.333333), Inches(7.5)
prs.core_properties.title = 'Transport Layer Security — Lê Anh Đức'
prs.core_properties.subject = 'Project 26 | M1–M3 | Lý thuyết 2 phút 30 giây'
prs.core_properties.author = 'Lê Anh Đức — 202417112'
prs.core_properties.keywords = 'TLS, ECDHE, Private CA, full handshake, benchmark'

C = {'bg': 'F7F7F2', 'ink': '162D3C', 'muted': '536772', 'teal': '007D76',
     'pale': 'E3F0EA', 'line': 'C8D5D3', 'white': 'FFFFFF', 'copper': 'AB5732',
     'sand': 'F4E9DF', 'navy': '193D50'}

def rgb(color):
    return RGBColor.from_string(C.get(color, color))

def rect(slide, x, y, w, h, fill, radius=False, stroke=None):
    shape = slide.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE if radius else MSO_SHAPE.RECTANGLE,
                                   Inches(x), Inches(y), Inches(w), Inches(h))
    shape.fill.solid()
    shape.fill.fore_color.rgb = rgb(fill)
    if stroke:
        shape.line.color.rgb = rgb(stroke)
        shape.line.width = Pt(1)
    else:
        shape.line.fill.background()
    if radius:
        shape.adjustments[0] = 0.08
    return shape

def text(slide, x, y, w, h, value, size=18, color='ink', bold=False, align=PP_ALIGN.LEFT):
    box = slide.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
    tf = box.text_frame
    tf.clear()
    tf.word_wrap = True
    tf.margin_left = tf.margin_right = 0
    tf.margin_top = tf.margin_bottom = 0
    for index, line in enumerate(value.split('\n')):
        p = tf.paragraphs[0] if index == 0 else tf.add_paragraph()
        p.text = line
        p.alignment = align
        p.space_before = Pt(0)
        p.space_after = Pt(3)
        p.font.name = 'Arial'
        p.font.size = Pt(size)
        p.font.bold = bold
        p.font.color.rgb = rgb(color)
    return box

def line(slide, x1, y1, x2, y2, color='teal', width=2):
    s = slide.shapes.add_connector(MSO_CONNECTOR.STRAIGHT, Inches(x1), Inches(y1), Inches(x2), Inches(y2))
    s.line.color.rgb = rgb(color)
    s.line.width = Pt(width)
    return s

def arrow(slide, x1, y, x2, label='', color='teal', label_size=14):
    line(slide, x1, y, x2, y, color)
    dx = -0.12 if x2 > x1 else 0.12
    line(slide, x2 + dx, y - .065, x2, y, color)
    line(slide, x2 + dx, y + .065, x2, y, color)
    if label:
        text(slide, min(x1,x2)+.12, y-.30, abs(x2-x1)-.24, .26, label,
             size=label_size, color=color, align=PP_ALIGN.CENTER)

def base(number, section, title, subtitle, timing, source):
    s = prs.slides.add_slide(prs.slide_layouts[6])
    s.background.fill.solid()
    s.background.fill.fore_color.rgb = rgb('bg')
    rect(s, 0, 0, 13.333333, .09, 'teal')
    text(s, .6, .37, 9.3, .25, f'PROJECT 26   /   {number:02d}   {section}', 11, 'teal', True)
    text(s, 10.3, .37, 2.43, .26, timing, 11, 'muted', align=PP_ALIGN.RIGHT)
    text(s, .6, .86, 12.2, .62, title, 30, 'ink', True)
    text(s, .6, 1.52, 12.1, .38, subtitle, 16, 'muted')
    line(s, .6, 6.94, 12.73, 6.94, 'line', .8)
    text(s, .6, 7.08, 3.6, .22, 'LÊ ANH ĐỨC  ·  202417112', 10, 'muted')
    text(s, 4.0, 7.08, 8.05, .22, source, 9, 'muted', align=PP_ALIGN.RIGHT)
    text(s, 12.22, 7.06, .5, .25, f'{number}/3', 11, 'teal', True, PP_ALIGN.RIGHT)
    return s

s = base(1, 'VAI TRÒ', 'TLS bảo vệ dữ liệu trên TCP',
         'Lab echo một dòng • loopback 127.0.0.1:8443 • xác thực server bằng Private CA',
         '00:00–00:45  /  45 GIÂY', 'RFC 8446 §1, §2  ·  Hợp đồng lab §3.2')
for x, title, sub in ((.6,'CLIENT','Tin ca.crt • kiểm tra localhost'),(5.45,'SERVER','Giữ server.key • gửi certificate')):
    rect(s,x,2.38,3.15,1.15,'navy',True)
    text(s,x+.22,2.56,2.75,.38,title,22,'white',True)
    text(s,x+.22,3.06,2.75,.26,sub,12,'white')
arrow(s,3.9,2.81,5.28,'Hello TLS',label_size=12)
arrow(s,5.28,3.37,3.9,'echo',label_size=12)
for i,(label,color) in enumerate((('Ứng dụng echo','white'),('TLS','pale'),('TCP → IP','white'))):
    rect(s,9.14,2.18+i*.58,3.58,.51,color,True,'line')
    text(s,9.25,2.27+i*.58,3.36,.29,label,17,'teal' if label=='TLS' else 'ink',label=='TLS',PP_ALIGN.CENTER)
text(s,9.14,4.01,3.58,.28,'TLS hoạt động trên TCP',14,'muted',align=PP_ALIGN.CENTER)
for x,title,desc in ((.6,'BÍ MẬT','Mã hóa nội dung\nbằng khóa phiên.'),
                     (4.75,'TOÀN VẸN','Phát hiện dữ liệu\nbị sửa đổi.'),
                     (8.9,'XÁC THỰC','Client kiểm tra\ndanh tính server.')):
    rect(s,x,4.68,3.83,1.65,'white',True,'line')
    rect(s,x,4.68,.07,1.65,'teal')
    text(s,x+.24,4.91,3.35,.35,title,20,'teal',True)
    text(s,x+.24,5.43,3.35,.69,desc,18)
s.notes_slide.notes_text_frame.text = (
    'MỐC 00:00–00:45 — 45 giây.\n'
    'Nhóm em minh họa TLS bằng một ứng dụng echo. Dữ liệu đi từ ứng dụng qua TLS rồi xuống TCP; '
    'đầu bên kia giải mã và trả lại nguyên thông điệp. TLS cung cấp ba thuộc tính: bí mật nội dung, '
    'phát hiện dữ liệu bị sửa đổi và xác thực đối tác. Trong lab, client xác thực server bằng chứng chỉ '
    'do Private CA ký; nhóm không triển khai chứng chỉ phía client. TCP cung cấp luồng byte tin cậy '
    'nhưng tự nó không có các cơ chế bảo mật này. Dữ liệu thử là Hello TLS, chạy trên loopback của cùng một máy.\n'
    'NHẤN: vị trí TLS / ba mục tiêu / xác thực server. Chuyển trang lúc 00:45.\n'
    'Nguồn: https://www.rfc-editor.org/rfc/rfc8446.html#section-1 ; docs/TLS_Project_Work_assignment.md §3.2.')

s = base(2,'TRAO ĐỔI KHÓA','ECDHE tạo bí mật; chữ ký xác thực server',
         'Full handshake TLS 1.3 trong lab • khóa tạm thời và khóa chứng chỉ có vai trò riêng',
         '00:45–01:30  /  45 GIÂY', 'RFC 8446 §2, §4.4.3, §7.1  ·  server.py / client.py')
for x,who,caption in ((.6,'CLIENT','Cặp khóa ECDHE tạm thời'),(9.35,'SERVER','Cặp khóa ECDHE tạm thời')):
    rect(s,x,2.17,3.38,1.28,'navy',True)
    text(s,x+.22,2.37,2.94,.4,who,22,'white',True)
    text(s,x+.22,2.94,2.94,.27,caption,14,'white')
arrow(s,4.18,2.59,9.12,'ClientHello: key_share',label_size=16)
arrow(s,9.12,3.35,4.18,'ServerHello: key_share',label_size=16)
text(s,4.18,3.57,4.94,.30,'Chỉ trao đổi phần công khai',15,'muted',align=PP_ALIGN.CENTER)
rect(s,.6,4.15,12.13,1.12,'pale',True)
for x,w,title,desc in ((.86,3.0,'CÙNG SHARED SECRET','Không gửi secret qua mạng'),
                       (4.95,3.0,'HKDF + TRANSCRIPT','Dẫn xuất khóa trong TLS 1.3'),
                       (9.1,3.26,'KHÓA PHIÊN','Theo chiều và giai đoạn')):
    text(s,x,4.35,w,.3,title,16,'teal',True)
    text(s,x,4.86,w,.27,desc,13,'ink')
arrow(s,3.99,4.71,4.68)
arrow(s,8.10,4.71,8.83)
rect(s,.6,5.62,7.0,.94,'white',True,'line')
text(s,.83,5.77,6.55,.30,'Certificate + chữ ký CertificateVerify',19,'ink',True)
text(s,.83,6.19,6.55,.24,'Xác thực server giữ private key tương ứng.',14,'muted')
rect(s,7.87,5.62,4.86,.94,'sand',True)
text(s,8.1,5.77,4.39,.3,'FORWARD SECRECY',19,'copper',True)
text(s,8.1,6.19,4.39,.24,'Nhờ ECDHE và hủy khóa tạm đúng cách.',13,'ink')
s.notes_slide.notes_text_frame.text = (
    'MỐC 00:45–01:30 — 45 giây.\n'
    'Với ECDHE, client và server tạo cặp khóa tạm thời, trao đổi phần công khai rồi tính cùng một bí mật chung. '
    'Bí mật này không được gửi trực tiếp qua mạng. Trong TLS 1.3, HKDF và transcript được dùng để dẫn xuất các khóa '
    'cho từng chiều và giai đoạn. Chứng chỉ chứa public key xác thực, còn server dùng private key tương ứng ký '
    'CertificateVerify. Vì vậy khóa xác thực khác khóa ECDHE tạm thời. Khi dùng và hủy khóa tạm đúng cách, '
    'lộ private key xác thực về sau không tự giải mã được những phiên đã ghi trước đó: đó là forward secrecy.\n'
    'NHẤN: key share công khai / secret không truyền / ECDHE khác khóa chứng chỉ. '
    'CertificateVerify ở trang này là TLS 1.3; TLS 1.2 ECDHE ký tham số ServerKeyExchange.\n'
    'Nguồn: https://www.rfc-editor.org/rfc/rfc8446.html#section-2 ; #section-4.4.3 ; #section-7.1.')

s = base(3,'HIỆU NĂNG','TLS 1.3 giảm một vòng chờ mạng',
         'Full handshake ECDHE, xác thực server • không TCP handshake, resumption, 0-RTT hay HRR',
         '01:30–02:30  /  60 GIÂY', 'RFC 5246 §7.3 · RFC 8446 §2 · Kết quả M3/M6: 10/12/2026')
for x,title,rtt in ((.6,'TLS 1.2','2 RTT'),(6.79,'TLS 1.3','1 RTT')):
    rect(s,x,2.14,5.94,3.23,'white',True,'line')
    text(s,x+.25,2.33,2.2,.4,title,24,'ink',True)
    text(s,x+3.25,2.30,2.35,.47,rtt,29,'teal',True,PP_ALIGN.RIGHT)
    a,b=x+.37,x+5.54
    text(s,a-.12,2.93,.7,.22,'Client',11,'muted')
    text(s,b-.51,2.93,.7,.22,'Server',11,'muted',align=PP_ALIGN.RIGHT)
    line(s,a,3.25,a,5.15,'line',1)
    line(s,b,3.25,b,5.15,'line',1)
    if title=='TLS 1.2':
        rows=[(3.49,True,'ClientHello'),(3.97,False,'ServerHello · Cert · SKE · SHD'),
              (4.45,True,'CKE · CCS · Finished'),(4.93,False,'CCS · Finished')]
    else:
        rows=[(3.49,True,'ClientHello + key_share'),(4.13,False,'ServerHello + {EE · Cert · CV · Finished}'),
              (4.93,True,'{Finished} → Application Data')]
    for y,forward,label in rows:
        arrow(s,a,y,b,label,label_size=12) if forward else arrow(s,b,y,a,label,label_size=12)
    text(s,x+.22,5.48,5.5,.26,'4 flight → client gửi data' if title=='TLS 1.2' else '3 flight → client gửi data; ticket đến sau',14,'muted')
samples = {}
for version in ('12','13'):
    with (ROOT/'results'/f'handshake_tls{version}.csv').open(encoding='utf-8',newline='') as f:
        values=[float(row['handshake_ms']) for row in csv.DictReader(f)]
    if len(values) != 30:
        raise ValueError(f'Expected 30 original samples for TLS {version}')
    samples[version]=statistics.median(values)
for x,version,label in ((.6,'12','TLS 1.2'),(3.01,'13','TLS 1.3')):
    rect(s,x,5.99,2.18,.73,'pale',True)
    text(s,x+.16,6.08,1.88,.20,f'{label} · MEDIAN',10,'teal',True)
    text(s,x+.16,6.32,1.88,.37,f'{samples[version]:.3f} ms',20,'ink',True)
text(s,5.65,5.99,7.08,.34,'30 mẫu / phiên bản · chỉ đo do_handshake()',18,'ink',True)
text(s,5.65,6.44,7.08,.30,'Localhost: số RTT giảm không đồng nghĩa thời gian giảm một nửa.',14,'muted')
s.notes_slide.notes_text_frame.text = (
    'MỐC 01:30–02:30 — 60 giây.\n'
    'Ở full handshake thông thường có ECDHE và xác thực server bằng chứng chỉ, TLS 1.2 cần hai vòng khứ hồi '
    'trước khi client gửi dữ liệu ứng dụng; TLS 1.3 cần một vòng, không tính TCP handshake. Capture của nhóm '
    'thấy bốn flight với TLS 1.2 và ba flight với TLS 1.3. Flight cuối của client 1.3 chứa Finished, sau đó client '
    'có thể gửi dữ liệu. Hai message NewSessionTicket là sau handshake nên không phải một vòng chờ bắt buộc. '
    'Nhóm đo 30 mẫu mỗi phiên bản, chỉ bấm giờ quanh do_handshake. Median lần lượt khoảng 2,464 và 2,084 mili giây. '
    'Kết quả trên localhost chịu chi phí xử lý và lập lịch, nên không thể kết luận TLS 1.3 luôn nhanh gấp đôi. '
    'Sau đây Vĩnh trình bày certificate và chi tiết handshake TLS 1.3.\n'
    'BẢN ĐỒ: TLS 1.2 frame 4/6/8/10, data 12; TLS 1.3 frame 4/6/8, data 10. '
    'SKE=ServerKeyExchange; SHD=ServerHelloDone; CKE=ClientKeyExchange; CCS=ChangeCipherSpec; '
    'EE=EncryptedExtensions; CV=CertificateVerify. Dấu ngoặc nhọn là message được mã hóa ở TLS 1.3. '
    'Sơ đồ lược CCS tương thích TLS 1.3 và ticket. TLS 1.2 flight 4 trong capture còn có NewSessionTicket; '
    'xem bảng M6 đầy đủ. Median được tính trực tiếp từ CSV gốc bằng statistics.median.\n'
    'Nguồn: https://www.rfc-editor.org/rfc/rfc5246.html#section-7.3 ; '
    'https://www.rfc-editor.org/rfc/rfc8446.html#section-2 ; results/handshake_comparison.md ; '
    'evidence/wireshark/README.md.')

path = OUT / 'TLS_Duc.pptx'
prs.save(path)
print(f'Created {path} (3 slides; editable shapes, speaker notes)')
