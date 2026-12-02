#!/usr/bin/env python3
"""Build the submitted experiment report from source-controlled content."""

from __future__ import annotations

from pathlib import Path

from PIL import Image, ImageDraw, ImageFont
from docx import Document
from docx.enum.section import WD_SECTION
from docx.enum.table import WD_CELL_VERTICAL_ALIGNMENT, WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Inches, Pt, RGBColor


ROOT = Path(__file__).resolve().parents[1]
OUTPUT = ROOT / "docs" / "实验报告.docx"
SCREENSHOT = ROOT / "docs" / "evidence" / "ui-simulated.png"
FIGURE = ROOT / "docs" / "evidence" / "ui-simulated-panels.png"

BLACK = RGBColor(0, 0, 0)
INK = RGBColor(31, 41, 50)
MUTED = RGBColor(82, 93, 104)
NAVY = "17324D"
PALE_BLUE = "F2F7FA"
WHITE = "FFFFFF"
BORDER = "D9D9D9"


def font_path() -> str:
    candidates = [
        Path("C:/Windows/Fonts/msyh.ttc"),
        Path("C:/Windows/Fonts/msyhbd.ttc"),
        Path("C:/Windows/Fonts/simhei.ttf"),
    ]
    for candidate in candidates:
        if candidate.exists():
            return str(candidate)
    raise FileNotFoundError("No Chinese font found")


def make_figure() -> None:
    source = Image.open(SCREENSHOT).convert("RGB")
    width, height = source.size
    top = source.crop((0, 0, width, min(980, height)))
    bottom = source.crop((0, max(0, height - 970), width, height))
    canvas = Image.new("RGB", (width * 2 + 24, max(top.height, bottom.height) + 42),
                       "#e8edf1")
    draw = ImageDraw.Draw(canvas)
    label_font = ImageFont.truetype(font_path(), 20)
    draw.text((8, 8), "手机页面顶部", fill="#17324d", font=label_font)
    draw.text((width + 32, 8), "页面下部与校时", fill="#17324d", font=label_font)
    canvas.paste(top, (8, 38))
    canvas.paste(bottom, (width + 24, 38))
    canvas.save(FIGURE)


def set_east_asia(style_or_run, name: str) -> None:
    style_or_run.font.name = name
    element = style_or_run._element
    rpr = element.get_or_add_rPr()
    rfonts = rpr.get_or_add_rFonts()
    rfonts.set(qn("w:ascii"), name)
    rfonts.set(qn("w:hAnsi"), name)
    rfonts.set(qn("w:eastAsia"), name)


def configure_styles(doc: Document) -> None:
    styles = doc.styles
    normal = styles["Normal"]
    set_east_asia(normal, "Microsoft YaHei")
    normal.font.size = Pt(10.5)
    normal.font.color.rgb = INK
    normal.paragraph_format.space_after = Pt(7)
    normal.paragraph_format.line_spacing = 1.28

    for style_name, size, before, after in [
        ("Title", 23, 0, 12),
        ("Heading 1", 16, 18, 7),
        ("Heading 2", 12.5, 12, 5),
        ("Heading 3", 11, 9, 4),
    ]:
        style = styles[style_name]
        set_east_asia(style, "Microsoft YaHei")
        style.font.size = Pt(size)
        style.font.bold = style_name != "Title"
        style.font.color.rgb = BLACK
        style.paragraph_format.space_before = Pt(before)
        style.paragraph_format.space_after = Pt(after)
        style.paragraph_format.keep_with_next = True

    title_style = styles["Title"]
    title_ppr = title_style._element.get_or_add_pPr()
    for border in title_ppr.findall(qn("w:pBdr")):
        title_ppr.remove(border)

    for name in ("List Bullet", "List Number"):
        style = styles[name]
        set_east_asia(style, "Microsoft YaHei")
        style.font.size = Pt(10.5)
        style.paragraph_format.space_after = Pt(4)


def add_page_number(paragraph) -> None:
    run = paragraph.add_run()
    fld_char_1 = OxmlElement("w:fldChar")
    fld_char_1.set(qn("w:fldCharType"), "begin")
    instr = OxmlElement("w:instrText")
    instr.set(qn("xml:space"), "preserve")
    instr.text = " PAGE "
    fld_char_2 = OxmlElement("w:fldChar")
    fld_char_2.set(qn("w:fldCharType"), "end")
    run._r.append(fld_char_1)
    run._r.append(instr)
    run._r.append(fld_char_2)
    run.font.size = Pt(8)
    run.font.color.rgb = MUTED


def set_cell_shading(cell, fill: str) -> None:
    tc_pr = cell._tc.get_or_add_tcPr()
    shd = tc_pr.find(qn("w:shd"))
    if shd is None:
        shd = OxmlElement("w:shd")
        tc_pr.append(shd)
    shd.set(qn("w:fill"), fill)


def set_cell_margins(cell, top=80, start=100, bottom=80, end=100) -> None:
    tc = cell._tc
    tc_pr = tc.get_or_add_tcPr()
    tc_mar = tc_pr.first_child_found_in("w:tcMar")
    if tc_mar is None:
        tc_mar = OxmlElement("w:tcMar")
        tc_pr.append(tc_mar)
    for margin, value in (
        ("top", top),
        ("start", start),
        ("bottom", bottom),
        ("end", end),
    ):
        node = tc_mar.find(qn(f"w:{margin}"))
        if node is None:
            node = OxmlElement(f"w:{margin}")
            tc_mar.append(node)
        node.set(qn("w:w"), str(value))
        node.set(qn("w:type"), "dxa")


def set_table_borders(table) -> None:
    tbl_pr = table._tbl.tblPr
    borders = tbl_pr.first_child_found_in("w:tblBorders")
    if borders is None:
        borders = OxmlElement("w:tblBorders")
        tbl_pr.append(borders)
    for edge in ("top", "left", "bottom", "right", "insideH", "insideV"):
        tag = f"w:{edge}"
        node = borders.find(qn(tag))
        if node is None:
            node = OxmlElement(tag)
            borders.append(node)
        node.set(qn("w:val"), "single")
        node.set(qn("w:sz"), "5")
        node.set(qn("w:space"), "0")
        node.set(qn("w:color"), BORDER)


def set_repeat_table_header(row) -> None:
    tr_pr = row._tr.get_or_add_trPr()
    tbl_header = OxmlElement("w:tblHeader")
    tbl_header.set(qn("w:val"), "true")
    tr_pr.append(tbl_header)


def set_row_cant_split(row) -> None:
    tr_pr = row._tr.get_or_add_trPr()
    cant_split = OxmlElement("w:cantSplit")
    tr_pr.append(cant_split)


def add_table(doc: Document, headers, rows, widths, font_size=9):
    table = doc.add_table(rows=1, cols=len(headers))
    table.alignment = WD_TABLE_ALIGNMENT.CENTER
    table.autofit = False
    set_table_borders(table)
    header = table.rows[0]
    set_repeat_table_header(header)
    for index, text in enumerate(headers):
        cell = header.cells[index]
        cell.width = Inches(widths[index])
        set_cell_shading(cell, NAVY)
        set_cell_margins(cell)
        cell.vertical_alignment = WD_CELL_VERTICAL_ALIGNMENT.CENTER
        paragraph = cell.paragraphs[0]
        paragraph.alignment = WD_ALIGN_PARAGRAPH.CENTER
        paragraph.paragraph_format.space_after = Pt(0)
        paragraph.paragraph_format.keep_with_next = True
        run = paragraph.add_run(text)
        run.bold = True
        run.font.size = Pt(font_size)
        run.font.color.rgb = RGBColor(255, 255, 255)
    for row_index, values in enumerate(rows):
        row = table.add_row()
        set_row_cant_split(row)
        for index, value in enumerate(values):
            cell = row.cells[index]
            cell.width = Inches(widths[index])
            set_cell_margins(cell)
            cell.vertical_alignment = WD_CELL_VERTICAL_ALIGNMENT.CENTER
            if row_index % 2 == 1:
                set_cell_shading(cell, PALE_BLUE)
            paragraph = cell.paragraphs[0]
            paragraph.paragraph_format.space_after = Pt(0)
            paragraph.paragraph_format.line_spacing = 1.08
            if row_index == 0:
                paragraph.paragraph_format.keep_with_next = True
            paragraph.alignment = (
                WD_ALIGN_PARAGRAPH.CENTER
                if index in (0, len(headers) - 1) or len(str(value)) < 15
                else WD_ALIGN_PARAGRAPH.LEFT
            )
            run = paragraph.add_run(str(value))
            run.font.size = Pt(font_size)
    doc.add_paragraph().paragraph_format.space_after = Pt(0)
    return table


def add_code(doc: Document, text: str) -> None:
    paragraph = doc.add_paragraph()
    paragraph.paragraph_format.left_indent = Inches(0.22)
    paragraph.paragraph_format.space_before = Pt(4)
    paragraph.paragraph_format.space_after = Pt(8)
    paragraph.paragraph_format.line_spacing = 1.05
    run = paragraph.add_run(text)
    run.font.name = "Consolas"
    run._element.get_or_add_rPr().get_or_add_rFonts().set(qn("w:eastAsia"), "Microsoft YaHei")
    run.font.size = Pt(8.5)
    run.font.color.rgb = RGBColor(48, 61, 71)


def add_caption(doc: Document, text: str) -> None:
    paragraph = doc.add_paragraph()
    paragraph.alignment = WD_ALIGN_PARAGRAPH.CENTER
    paragraph.paragraph_format.space_after = Pt(10)
    run = paragraph.add_run(text)
    run.italic = True
    run.font.size = Pt(8.5)
    run.font.color.rgb = MUTED


def page_break(doc: Document) -> None:
    doc.add_page_break()


def build() -> None:
    make_figure()
    doc = Document()
    configure_styles(doc)
    section = doc.sections[0]
    section.page_width = Inches(8.5)
    section.page_height = Inches(11)
    section.top_margin = Inches(0.72)
    section.bottom_margin = Inches(0.68)
    section.left_margin = Inches(0.78)
    section.right_margin = Inches(0.78)
    footer = section.footer
    footer_paragraph = footer.paragraphs[0]
    footer_paragraph.alignment = WD_ALIGN_PARAGRAPH.CENTER
    add_page_number(footer_paragraph)

    title = doc.add_paragraph(style="Title")
    title.alignment = WD_ALIGN_PARAGRAPH.LEFT
    title.add_run("STM32 DHT11 串口到网页实验报告")
    subtitle = doc.add_paragraph()
    subtitle.paragraph_format.space_after = Pt(18)
    run = subtitle.add_run("Windows 11 环境下 CubeMX 与 Keil 实现、软件验证及实板验收记录")
    run.font.size = Pt(12)
    run.font.color.rgb = MUTED
    intro = doc.add_paragraph()
    intro.paragraph_format.space_after = Pt(14)
    intro.add_run(
        "本报告说明如何把前一实验的 DHT11、LCD、软件时钟和七字节校时扩展为"
        " 串口到 HTTP 的完整链路。电脑承担串口到网络的网关，手机通过同一 WLAN "
        "访问电脑 10.205.227.119:8765。工程和上位机已经完成软件测试与 Keil 构建，当前尚未"
        "连接开发板；T1 至 T10 的实板项目在本文中明确标为未实测或部分软件验证。"
    )
    add_table(
        doc,
        ["项目", "内容"],
        [
            ("开发板", "星火 STM32F407ZET6，LQFP144"),
            ("开发路线", "CubeMX + Keil MDK，Arm Compiler 6.24"),
            ("电脑系统", "Windows 11"),
            ("固件状态", "完整重建 0 Error(s), 0 Warning(s)"),
            ("上位机状态", "29 项 Python 测试通过，HTTP 202 与 TIME OK 流程实测"),
            ("实板状态", "尚未连接开发板，需用户下载后完成 T1 至 T10"),
            ("报告日期", "2026-12-01"),
        ],
        [1.35, 5.55],
        9.3,
    )
    doc.add_heading("1 实验目标与系统结构", level=1)
    doc.add_paragraph(
        "本实验在已有本地显示基础上增加 USART1 经板载 USB 串口桥到电脑的上传链路。"
        "电脑启动 HTTP 服务，手机浏览器每秒读取电脑内存中的最新有效缓存，"
        "不直接访问串口。开发板本身不使用 Wi-Fi。"
    )
    add_code(
        doc,
        "DHT11 -> PC13 -> STM32 采集\n"
        "STM32 -> USART1 -> USB 串口桥 -> Windows COMx\n"
        "Windows 串口线程 -> 内存缓存 -> HTTP :8765 -> 手机浏览器",
    )
    doc.add_paragraph(
        "电脑或网络异常不能停止本地功能。LCD 日期时间、DHT11 采集、TIM6 软件秒、"
        "TIM7 数码管扫描和 PE0/1/2 按键调时仍由开发板独立运行。"
    )
    doc.add_heading("1.1 固定硬件配置", level=2)
    add_table(
        doc,
        ["资源", "配置"],
        [
            ("HSE", "8 MHz"),
            ("SYSCLK", "168 MHz；HCLK 168 MHz"),
            ("APB1 / 定时器", "APB1 42 MHz；定时器 84 MHz"),
            ("TIM6", "PSC 8399，ARR 9999，1 Hz"),
            ("TIM7", "PSC 83，ARR 999，1 kHz"),
            ("DHT11", "PC13，开漏输出与双边沿输入动态切换"),
            ("LCD / 数码管", "FSMC NE3 / NE4"),
            ("按键", "PE0/1/2 分别调时、分、秒"),
            ("USART1", "PA9/PA10，115200 8N1，无流控"),
            ("下载调试", "CMSIS-DAP/SWD，PA13/PA14"),
        ],
        [1.45, 5.45],
        9.1,
    )
    doc.add_paragraph(
        "基础版未启用 RTC。复位恢复 2022-05-09 Monday 09:30:25，午夜只回绕时分秒，"
        "日期不自动进位，断电不保持。"
    )

    doc.add_heading("2 工程实现", level=1)
    add_table(
        doc,
        ["模块", "职责"],
        [
            ("clock_app.c", "时间状态、按键、七字节组包、ACK/TIME 和 ENV/ERR 输出入口"),
            ("clock_protocol.c", "年份、月份、闰年、星期、时分秒校验"),
            ("uart_protocol.c", "中断队列、七字节组包、0xFF 重同步"),
            ("device_protocol.c", "有界生成四类文本业务消息"),
            ("dht11.c", "PC13 非阻塞采集、校验、失败计数并保留旧值"),
            ("display.c", "LCD 日期时间、温湿度、UART 和采集状态局部刷新"),
            ("host/server.py", "独占串口线程、同端口重连、HTTP API"),
            ("host/state.py", "最新值、180 条历史、7 秒时效和校时状态"),
            ("host/index.html", "手机优先页面、大字温湿度、趋势与状态"),
        ],
        [1.55, 5.35],
        8.8,
    )
    doc.add_paragraph(
        "Keil 工程保留启动文件、HAL、CMSIS、LCD 字模和 .ioc 配置。新增源文件已加入"
        " UartDhtLab.uvprojx，ARM Compiler 6 使用 MicroLIB。"
    )

    doc.add_heading("3 业务协议", level=1)
    doc.add_paragraph(
        "所有上行消息是以回车换行结束的单行文本。电脑按行重组，不能假设一次 read "
        "会得到完整消息。"
    )
    add_table(
        doc,
        ["消息", "格式", "用途"],
        [
            ("ENV", "ENV,seq,t_x10,rh_x10,OK,时间", "一次有效 DHT11 样本"),
            ("ERR", "ERR,SENSOR,code,failures", "一次 DHT11 失败"),
            ("ACK", "ACK,frame,VALID/INVALID", "七字节组已结束及整组合法性"),
            ("TIME", "TIME,OK,时间", "开发板已提交校时"),
            ("TIME", "TIME,ERR,原因,原时间", "拒绝校时且旧时钟不变"),
        ],
        [0.75, 3.15, 3.0],
        8.8,
    )
    add_code(
        doc,
        "ENV,17,235,620,OK,2026-12-01 13:02:22\n"
        "ERR,SENSOR,3,12\n"
        "ACK,9,VALID\n"
        "TIME,OK,2026-12-01 13:02:22",
    )
    doc.add_paragraph(
        "ENV 示例表示序号 17、23.5 摄氏度、62.0%RH。温湿度使用 10 倍整数，"
        "避免嵌入式浮点格式化。失败消息不更新电脑最后有效值。"
    )
    doc.add_heading("3.1 为什么旧二进制 ACK 不能继续使用", level=2)
    doc.add_paragraph(
        "旧版每个输入字节返回一个累计计数字节，它只能表示字节经过，不能表达日期"
        "是否被接受。新版一组七字节只返回一个文本 ACK，并另发 TIME 表示是否真正"
        "提交。网页只有在收到 TIME,OK 后才显示校时成功。"
    )
    doc.add_heading("3.2 七字节下行与 0xFF 重同步", level=2)
    doc.add_paragraph(
        "日期包仍没有帧头，字段依次为年份减 2000、月、日、星期、时、分、秒。"
        "上位机先发送七个 0xFF，再发送实际七字节。固件收到任一 0xFF 就清空当前"
        "位置，不把它当作日期字段，因此此前残留 1 至 6 字节时也能恢复边界。"
    )
    doc.add_paragraph(
        "选择 0xFF 是因为有效日期包中所有字段都不可能为 255；0x00 可以合法表示"
        "2000 年、0 时、0 分或 0 秒，不能作为可靠的包外标记。"
    )

    doc.add_heading("4 采集、缓存与状态判定", level=1)
    add_table(
        doc,
        ["状态", "判定"],
        [
            ("正常", "串口在线、最近采集成功、最近有效样本年龄不超过 7 秒"),
            ("采集异常", "收到 ERR,SENSOR；保留旧温湿度，但禁止显示正常"),
            ("数据过期", "最近有效样本年龄大于 7 秒"),
            ("串口断开", "COM 口读写失败；继续尝试同一端口重连"),
            ("服务不可用", "网页请求失败；不得保留绿色正常状态"),
        ],
        [1.25, 5.65],
        9.0,
    )
    doc.add_paragraph(
        "每个 HTTP 请求只读取内存快照。历史使用最大长度 180 的 deque，只保存有效"
        "样本且不持久化。刷新网页不会打开串口或触发新采样。"
    )
    doc.add_paragraph(
        "电脑接收时间来自上位机，开发板时间来自 TIM6 软件计时，两者同时显示，"
        "便于观察 USB 和线程延迟。开发板复位后恢复初值，必须重新校时。"
    )

    doc.add_heading("5 校时流程和端口", level=1)
    add_code(
        doc,
        "手机点击 -> POST /api/time -> HTTP 202 排队\n"
        "-> 串口 TX: FF FF FF FF FF FF FF -> TX: 年 月 日 星期 时 分 秒\n"
        "-> 开发板整组校验 -> RX: ACK,VALID/INVALID -> RX: TIME,OK/ERR\n"
        "-> 下一次每秒轮询显示确认结果",
    )
    doc.add_paragraph(
        "HTTP 202 只表示请求已排队。串口离线返回 503，已有请求未完成返回 409，"
        "等待 TIME 超过 3 秒转 error。"
    )
    add_table(
        doc,
        ["项", "本工程用途"],
        [
            ("TCP 8765", "电脑实际 HTTP 服务端口，本机和手机都访问此端口"),
            ("TCP 9000", "本工程未监听，不能当作本实验网页端口"),
            ("TCP 8766", "本工程未监听，不能当作本实验网页端口"),
            ("127.0.0.1", "仅电脑回环地址，手机不可使用"),
            ("电脑 WLAN IPv4", "当前为 10.205.227.119；IP 变化时重新查询"),
            ("ESP IP", "基础路线没有 ESP，因此没有 ESP IP"),
        ],
        [1.4, 5.5],
        9.0,
    )
    doc.add_paragraph(
        "如果教师另发 ESP 方案，9000 和 8766 应按该方案拓扑解释。不能把电脑 IP、"
        "ESP IP 或 127.0.0.1 互换。手机访问电脑 WLAN 网卡 IPv4 "
        "10.205.227.119 加 8765。"
    )
    doc.add_heading("5.1 WLAN 连接与访问", level=2)
    for item in (
        "手机与电脑连接同一 WLAN。",
        "当前 WLAN 网卡名称为 WLAN，IPv4 为 10.205.227.119。",
        "启动 python -m host.server --port COMx --http-port 8765。",
        "手机访问 http://10.205.227.119:8765。",
        "IP 变化时运行 ipconfig，以 WLAN 网卡当时的 IPv4 为准。",
    ):
        doc.add_paragraph(item, style="List Bullet")
    doc.add_heading("5.2 防火墙与监听检查", level=2)
    doc.add_paragraph(
        "当前 Windows 将 WLAN 识别为公用网络。首次启动 Python 时可能弹出网络访问提示，"
        "仅在受控实验网络放行 TCP 8765。管理员 PowerShell 可建立名为 SmartEnvLab 8765 的入站规则，"
        "实验结束后可按教学环境要求停用该规则。"
    )
    add_code(
        doc,
        "New-NetFirewallRule -DisplayName \"SmartEnvLab 8765\" -Direction Inbound "
        "-Protocol TCP -LocalPort 8765 -Action Allow -Profile Public\n"
        "Get-NetTCPConnection -LocalPort 8765 -State Listen",
    )
    doc.add_paragraph(
        "若本机 127.0.0.1:8765 可用而手机打不开，依次检查手机与电脑是否在同一 WLAN、"
        "URL 是否使用 WLAN IPv4 10.205.227.119、Windows 网络类型和防火墙规则。不要用串口正常"
        "推断 HTTP 已监听，也不要用网页 202 推断开发板已校时。"
    )
    doc.add_heading("5.3 本机与手机访问差异", level=2)
    doc.add_paragraph(
        "本机回环只经过 Windows 协议栈，可先验证服务进程和页面是否正常。手机访问"
        "还要经过 WLAN 网卡、Wi-Fi 关联和入站防火墙，因此本机页面能打开不能证明"
        "手机地址可用。"
    )
    add_code(
        doc,
        "http://127.0.0.1:8765                 # 仅电脑本机\n"
        "http://10.205.227.119:8765           # 当前电脑WLAN地址\n"
        "http://0.0.0.0:8765                  # 错误，浏览器不能把它当手机地址",
    )
    doc.add_paragraph(
        "服务绑定 0.0.0.0 表示监听所有本机网卡，不表示用户应在浏览器输入 0.0.0.0。"
        "若电脑同时有有线、Wi-Fi 和虚拟网卡，应选择 WLAN 网卡当前显示的 IPv4。"
    )

    doc.add_heading("6 手机页面", level=1)
    doc.add_paragraph(
        "页面保留深色科技风格、大字温湿度、独立量程趋势、传感器状态、接收时间、"
        "开发板软件时钟、采集序号和校时按钮。下面截图来自确定性模拟模式，"
        "页面明确显示 SIMULATED 警告，不能当作实板测量证据。"
    )
    doc.add_picture(str(FIGURE), width=Inches(6.2))
    doc.paragraphs[-1].alignment = WD_ALIGN_PARAGRAPH.CENTER
    add_caption(doc, "图 1 手机宽度下的模拟界面，左侧为顶部，右侧为下部与校时结果")
    doc.add_paragraph(
        "页面中的绿色只用于在线、采集成功且数据仍新鲜的组合状态。采集异常使用红色，"
        "数据过期使用黄色，串口或服务断开使用明确的文字提示。趋势保留最近 180 条"
        "有效样本，两条曲线各自使用独立量程。"
    )

    doc.add_heading("7 软件验证", level=1)
    doc.add_heading("7.1 Python 测试", level=2)
    doc.add_paragraph(
        "执行 python -m unittest discover -s host\\tests -t . -v，共 29 项通过。"
        "覆盖文本协议、任意分片重组、七字节编码、缓存上限、传感器错误保留旧值、"
        "7 秒时效边界、HTTP 202/409/503、串口断线重连和模拟数据标识。"
    )
    add_table(
        doc,
        ["类别", "实际覆盖"],
        [
            ("行重组", "在所有内部字节边界切分仍恢复完整 ENV"),
            ("校时", "先 7 个 0xFF 再发送七字节实际日期"),
            ("缓存", "最新值、接收时间、最多 180 条"),
            ("异常", "7.0 秒 fresh，7.001 秒 stale；断线禁止 normal"),
            ("HTTP", "202 只排队、409 忙、503 离线、no-store"),
            ("串口线程", "接收分片 ENV、TIME 确认、断线后同端口重连"),
        ],
        [1.25, 5.65],
        9.0,
    )
    doc.add_heading("7.2 C 协议测试", level=2)
    doc.add_paragraph(
        "business protocol tests 输出 PASS；UART protocol tests 输出 all UART "
        "protocol tests passed；日期测试输出 all clock protocol tests passed。"
        "UART 测试逐一制造 1 至 6 字节错位，并用一个 0xFF 恢复实际日期包边界。"
    )
    doc.add_heading("7.3 Keil 构建", level=2)
    add_code(
        doc,
        "Using Compiler V6.24\n"
        "Program Size: Code=13252 RO-data=13964 RW-data=36 ZI-data=1884\n"
        'UartDhtLab.axf - 0 Error(s), 0 Warning(s).',
    )
    doc.add_paragraph(
        "固件同时生成 AXF、HEX 和 map。该结果只证明电脑上的完整重建成功，"
        "不证明下载、运行或真实 DHT11 测量通过。"
    )

    doc.add_heading("8 T1 至 T10 验收记录", level=1)
    add_table(
        doc,
        ["编号", "预期", "当前证据", "结论"],
        [
            ("T1", "LCD、时钟和采集继续工作", "HEX/AXF 已生成", "未实测"),
            ("T2", "每次成功形成完整 ENV", "C/Python 协议测试通过", "部分软件验证"),
            ("T3", "本机网页真实数据更新", "模拟 HTTP 已实测", "部分软件验证"),
            ("T4", "手机与电脑相同数据", "页面按手机宽度渲染", "未实测"),
            ("T5", "TIME 确认后显示成功", "串口假设备端到端通过", "部分软件验证"),
            ("T6", "非法日期拒绝且原时钟不变", "日期校验测试通过", "部分软件验证"),
            ("T7", "失败保留旧值并标错", "状态测试通过", "部分软件验证"),
            ("T8", "超过 7 秒标为过期", "7.0/7.001 秒测试通过", "部分软件验证"),
            ("T9", "USB 拔出后断开并恢复", "假串口重连测试通过", "部分软件验证"),
            ("T10", "服务停止显示不可用", "HTTP 失败分支已实现", "未实测"),
        ],
        [0.5, 2.35, 2.55, 1.5],
        8.2,
    )
    doc.add_paragraph(
        "实板测试时需填写实际 COM、网络方式、电脑 WLAN IPv4、手机 URL、输入、实际结果、"
        "证据文件名和是否通过。模拟值不能填入真实硬件测量结果。"
    )

    doc.add_heading("9 验收操作", level=1)
    doc.add_heading("9.1 正常链路", level=2)
    for item in (
        "F7 编译，F8 下载，确认 Verified OK。",
        "退出调试并复位，检查 LCD、数码管、DHT11 和 PE0/1/2。",
        "关闭串口助手，启动 python -m host.server --port COMx。",
        "串口助手阶段应看到完整 ENV；运行上位机时串口助手必须关闭。",
        "本机访问 127.0.0.1:8765，再让手机访问 10.205.227.119:8765。",
        "点击校时，必须收到开发板 TIME,OK 后才记录成功。",
    ):
        doc.add_paragraph(item, style="List Number")
    doc.add_heading("9.2 非法日期", level=2)
    doc.add_paragraph(
        "关闭 HTTP 服务，运行 protocol_tool.py set-time --port COMx --invalid-demo。"
        "工具发送 7 个 0xFF 和 2026-02-30 12:00:00。预期 ACK,INVALID 与 "
        "TIME,ERR,INVALID_DATE，LCD 原时钟不变。"
    )
    doc.add_heading("9.3 故障注入", level=2)
    doc.add_paragraph(
        "T7 只在测试副本中把 DHT11 成功解码后的局部 status 强制改为 3，观察 ERR "
        "和旧值保留，再恢复正式代码重新下载。T8 使用另一测试副本，在首次成功后"
        "暂停启动采集但保持 USART/HTTP 运行，观察第 8 秒起过期。没有真实条件或"
        "测试副本证据时写未实测。"
    )
    doc.add_heading("9.4 断线与服务停止", level=2)
    doc.add_paragraph(
        "T9 运行中拔出 USB，网页应显示断开并重连同一 COM 口。T10 停止 Python 服务"
        "后刷新网页，应显示服务不可用。不得把旧缓存或 HTTP 202 显示成当前成功。"
    )

    doc.add_heading("10 IP 与网络记录", level=1)
    add_table(
        doc,
        ["字段", "实测填写"],
        [
            ("网络方式", "同一 WLAN"),
            ("电脑 WLAN 网卡", "WLAN"),
            ("电脑 IPv4", "10.205.227.119"),
            ("手机 IPv4", ""),
            ("手机访问 URL", "http://10.205.227.119:8765/"),
            ("Windows 网络类型", "公用"),
            ("防火墙规则", ""),
            ("实际 COM 口", ""),
        ],
        [1.65, 5.25],
        9.0,
    )

    doc.add_heading("11 真实排错案例", level=1)
    doc.add_paragraph(
        "现象：直接运行 python host/server.py --simulator 后服务退出，报 "
        "ModuleNotFoundError: No module named host。"
    )
    doc.add_paragraph(
        "定位：直接执行文件时 Python 把 host 目录作为模块根，而程序使用从工程根"
        "开始的 host.protocol 导入。使用 python -m host.server 时路径正确，"
        "表明协议和 HTTP 代码本身没有崩溃。"
    )
    doc.add_paragraph(
        "处理：入口检测 __package__，直接运行时把工程根加入 sys.path，同时保留"
        "模块运行方式。修复后 /api/health 返回 ok，模拟 POST 202 随后收到 TIME OK。"
    )
    doc.add_paragraph(
        "结论：先读完整 traceback，区分导入路径、串口占用和服务监听三类故障，"
        "不能把所有“网页打不开”都归因于开发板。"
    )

    doc.add_heading("12 功能边界与提交状态", level=1)
    for item in (
        "基础版未使用 RTC，复位恢复初值，日期不自动跨日，断电不保持。",
        "COM 口名变化时必须停止服务并以新端口重启。",
        "历史最多 180 条，上位机重启不保留。",
        "模拟数据明确标注，不能代替实板验收。",
        "9000 和 8766 在本工程未监听，基础路线没有 ESP。",
    ):
        doc.add_paragraph(item, style="List Bullet")
    doc.add_paragraph(
        "工程已包含完整 Keil 工程、.ioc、构建产物、上位机源码、启动参数、"
        "协议测试、模拟页面截图和本报告。仍需用户接入实板，完成并填写 T1 至 T10 "
        "的真实截图或视频。"
    )
    doc.add_heading("12.1 启动参数", level=2)
    add_code(
        doc,
        "python -m host.server --list-ports\n"
        "python -m host.server --port COM5 --http-port 8765\n"
        "python -m host.server --simulator --http-port 8765",
    )
    doc.add_paragraph(
        "实板模式必须给出实际 COM 口。模拟模式用于软件预检，启动后页面仍必须显示"
        " SIMULATED。端口名变化时停止旧进程，再用新 COM 口重新启动。"
    )
    doc.add_heading("13 现场解释要点", level=1)
    for item in (
        "数据从哪里来：PC13 读取真实 DHT11，电脑不会在网页请求时重新采样。",
        "ACK 与 TIME 的区别：ACK 只说明七字节组结束，TIME,OK 才说明日期已提交。",
        "202 的含义：请求已排队，页面必须继续轮询直到开发板返回结果。",
        "0xFF 的作用：立即清空实际日期包之外的分组位置；0x00 是合法字段值。",
        "旧值保留与过期：ERR 保留读数但标异常，超过 7 秒后同时标为过期。",
        "端口与 IP：本路线只有电脑 8765，基础路线没有 ESP，9000/8766 未监听。",
    ):
        doc.add_paragraph(item, style="List Bullet")

    doc.save(OUTPUT)
    print(OUTPUT)


if __name__ == "__main__":
    build()
